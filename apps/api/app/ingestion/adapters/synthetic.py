import json

from app.core.config import settings

from ..base import Adapter, Ent, Record, Rel, SourceInfo


class Synthetic(Adapter):
    replayable = False
    info = SourceInfo("synthetic-demo", "KASKAD practice region", "https://example.org/", "Invented organisations for trying out scenarios. None of them exist.",
                      "CC0 1.0", 24 * 365, None, "Entirely fictional. Kept apart from real intelligence everywhere in KASKAD.")

    def fetch(self, http):
        data = json.loads((settings().data_dir / "demo" / "synthetic.json").read_text("utf-8"))
        self.nodes = {n["key"]: n for n in data["nodes"]}
        return data["nodes"]

    def entity(self, n) -> Ent:
        return Ent(n["type"], f"demo:{n['key']}", n["name"], n["description"], verification="unverified", synthetic=True,
                   meta={"synthetic": True, "service": n.get("service")})

    def parse_one(self, n):
        me = self.entity(n)
        rels = [Rel(me, self.entity(self.nodes[d["on"]]), "depends_on", "hypothetical", d.get("confidence", 1.0), d["why"],
                    reference="Synthetic dataset") for d in n.get("depends_on", [])]
        yield Record(n["key"], n, [me], rels=rels)
