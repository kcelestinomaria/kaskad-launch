"""Build KASKAD's engraved world from Natural Earth (public domain).

No tile server is involved. Every country is filled with parallel strokes at its own angle; the interface
sets stroke weight from data. Strokes cover a whole country evenly on purpose: sources tell us the country,
not the street, so nothing on the map suggests a more exact position.

Usage: python scripts/build_geo.py <ne_50m_admin_0_countries.geojson>
"""

import json
import math
import sys
from pathlib import Path
from zoneinfo import ZoneInfo  # noqa: F401  (tzdata must be installed)
import importlib.resources as res

from shapely import affinity
from shapely.geometry import LineString, MultiLineString, box, mapping, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
ANGLES = [22, 67, 112, 157, 45, 135, 0, 90]
# Finer strokes appear as the reader zooms in. Each level adds strokes between the previous ones.
LEVELS = 3
SPACING = 1.0  # degrees of web-mercator x at the equator


def merc(x, y, z=None):
    f = lambda v: math.degrees(math.log(math.tan(math.pi / 4 + math.radians(max(-84, min(84, v))) / 2)))
    return (x, f(y)) if isinstance(x, (int, float)) else (list(x), [f(v) for v in y])


def unmerc(x, y):
    return x, math.degrees(2 * math.atan(math.exp(math.radians(y))) - math.pi / 2)


def lines_of(g):
    if g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [g]
    return [l for p in getattr(g, "geoms", []) for l in lines_of(p)]


def coords(l):
    return [[round(a, 3), round(b, 3)] for a, b in (unmerc(*p) for p in l.coords)]


def main(path):
    feats = json.loads(Path(path).read_text("utf-8"))["features"]
    rows, geoms = [], []
    for f in feats:
        p = f["properties"]
        iso = p["ISO_A2_EH"] if p["ISO_A2_EH"] not in ("-99", None) else p["ISO_A2"]
        if p["NAME"] == "Kosovo":
            iso = "XK"
        if iso in ("-99", None) or len(iso) != 2:
            continue
        if any(r["iso"] == iso for r in rows):
            continue
        g = transform(merc, shape(f["geometry"]).buffer(0))
        rows.append({"iso": iso, "name": "United States" if iso == "US" else p["NAME_EN"].replace("People's Republic of China", "China"), "long": p["NAME_LONG"], "continent": p["CONTINENT"],
                     "lat": round(p["LABEL_Y"], 2), "lon": round(p["LABEL_X"], 2)})
        geoms.append(g)
    (ROOT / "data/geo/countries.json").write_text(json.dumps(rows, ensure_ascii=False), "utf-8")

    # Neighbouring countries never share a stroke angle.
    tree, angle = STRtree(geoms), {}
    for i in sorted(range(len(geoms)), key=lambda i: -geoms[i].area):
        used = {angle[j] for j in tree.query(geoms[i].buffer(0.3)) if j in angle and geoms[j].distance(geoms[i]) < 0.3}
        pref = ANGLES[i % 4:4] + ANGLES[: i % 4] + ANGLES[4:]
        angle[i] = next((a for a in pref if a not in used), pref[0])

    hatch, fill = [], []
    for i, (r, g) in enumerate(zip(rows, geoms)):
        if r["iso"] == "AQ":
            continue
        fill.append({"type": "Feature", "properties": {"iso": r["iso"], "name": r["name"]},
                     "geometry": mapping(transform(lambda x, y: tuple(map(list, zip(*[unmerc(a, b) for a, b in zip(x, y)]))), g.simplify(0.06)))})
        fill[-1]["geometry"] = json.loads(json.dumps(fill[-1]["geometry"]), parse_float=lambda s: round(float(s), 3))
        # Mercator stretches the north. Widening the spacing by the same factor keeps ink density equal on the globe.
        stretch = min(1 / math.cos(math.radians(min(78, abs(r["lat"])))), 3.2)
        small = math.sqrt(g.area)
        step = SPACING * stretch * (0.5 if small < 4 else 0.72 if small < 9 else 1)
        c = g.centroid
        turned = affinity.rotate(g, -angle[i], origin=c)
        x0, y0, x1, y1 = turned.bounds
        for level in range(LEVELS):
            gap = step / 2**level
            n0, n1 = math.floor((y0 - c.y) / gap), math.ceil((y1 - c.y) / gap)
            out = []
            for n in range(n0, n1 + 1):
                if level and n % 2 == 0:
                    continue  # already drawn by a coarser level
                y = c.y + n * gap
                cut = turned.intersection(LineString([(x0 - 1, y), (x1 + 1, y)]))
                for l in lines_of(cut):
                    if l.length < gap * 0.35:
                        continue
                    l = affinity.rotate(l, angle[i], origin=c)
                    if l.length > 6:  # bend long strokes with the globe
                        l = l.segmentize(4)
                    out.append(coords(l))
            if out:
                hatch.append({"type": "Feature", "properties": {"iso": r["iso"], "level": level},
                              "geometry": {"type": "MultiLineString", "coordinates": out}})

    # Water lining: the ripples old chart engravers drew along a coast.
    land = unary_union([g.simplify(0.12).buffer(0) for r, g in zip(rows, geoms) if r["iso"] != "AQ"])
    world = box(-179.9, -120, 179.9, 170)
    water = []
    for k, d in enumerate((0.55, 1.25, 2.1, 3.1, 4.3)):
        ring = land.buffer(d, quad_segs=5).simplify(0.07).boundary.intersection(world.buffer(-0.2))
        water.append({"type": "Feature", "properties": {"k": k}, "geometry": {"type": "MultiLineString",
                      "coordinates": [coords(l) for l in lines_of(ring) if l.length > 1.2]}})
    for name, data in (("hatch", hatch), ("countries", fill), ("water", water)):
        out = ROOT / f"apps/web/public/geo/{name}.json"
        out.write_text(json.dumps({"type": "FeatureCollection", "features": data}, separators=(",", ":")), "utf-8")
        print(name, len(data), f"{out.stat().st_size / 1e6:.2f} MB")

    zones = {}
    for line in res.files("tzdata").joinpath("zoneinfo/zone.tab").read_text("utf-8").splitlines():
        if line and line[0] != "#":
            iso, _, tz, *_ = line.split("\t")
            zones[tz] = iso
    (ROOT / "apps/web/src/data/timezones.json").write_text(json.dumps(zones, separators=(",", ":")), "utf-8")
    slim = [{k: r[k] for k in ("iso", "name", "lat", "lon")} for r in rows]
    (ROOT / "apps/web/src/data/countries.json").write_text(json.dumps(slim, ensure_ascii=False, separators=(",", ":")), "utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
