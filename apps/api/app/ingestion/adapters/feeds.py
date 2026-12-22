"""National agency advisories and security news. One small configurable reader for RSS and Atom."""

import re
from datetime import date
from urllib.parse import urlparse

from defusedxml import ElementTree as ET

from ..base import CVE_RE, Adapter, Ent, Ev, Record, Rel, SourceInfo, get, plain_text, safe_url, slug, when
from ..places import countries, country, find_countries, find_sectors, sector
from .common import vulnerability

INCIDENT = re.compile(
    r"breach|cyber-?attack|hack(?:ed|ers)|ransomware|stolen|disrupt|outage|leak|compromis|extort|knocked offline|"
    r"cyberangrepp|dataintrång|läck|utpressning|överbelastning|hackerdrabb", re.I)
NOT_INCIDENT = re.compile(r"^(?:why|how|what|when|the case for|webinar|\d+ (?:ways|tips))\b|webinar|sponsored", re.I)
HARM = re.compile(r"drabbat|drabbades|utsatts? för|har läckt|läckts|stulit|stulits|stals|intrång (?:hos|i|mot)|angrepp mot|ligger nere|slogs ut", re.I)
KINDS = {"ransomware": r"ransomware|utpressning|extort", "data theft": r"breach|stolen|leak|expos|läck|dataintrång",
         "disruption": r"disrupt|outage|offline|överbelastning|ddos|avbrott"}


def parse_feed(xml: bytes) -> list[dict]:
    root = ET.fromstring(xml.lstrip())
    out = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] not in {"item", "entry"}:
            continue
        f: dict[str, str] = {}
        for child in node:
            tag = child.tag.rsplit("}", 1)[-1]
            text = child.get("href") if tag == "link" and child.get("href") else (child.text or "")
            if tag not in f or not f[tag].strip():
                f[tag] = text.strip()
        out.append({"title": plain_text(f.get("title"), 300), "link": f.get("link", ""),
                    "date": f.get("pubDate") or f.get("published") or f.get("date") or f.get("updated") or "",
                    "body": f.get("content") or f.get("encoded") or f.get("description") or f.get("summary") or ""})
    return out


class Advisories(Adapter):
    def __init__(self, info: SourceInfo, feeds: list[str], language: str = "en", keep: str | None = None):
        self.info, self.feeds, self.language = info, feeds, language
        self.keep = re.compile(keep, re.I) if keep else None

    def fetch(self, http):
        for url in self.feeds:
            yield from parse_feed(get(http, url).content)

    def parse_one(self, item):
        link = safe_url(item["link"])
        if not link or not item["title"]:
            raise ValueError(f"entry without a usable link or title: {item['title'][:80]!r}")
        if self.keep and not self.keep.search(item["title"] + " " + item["link"]):
            return
        published, body = when(item["date"]), plain_text(item["body"], 900)
        cves = list(dict.fromkeys(c.upper() for c in CVE_RE.findall(item["title"] + " " + item["body"])))
        adv = Ent("advisory", link, item["title"], body or None, first_seen=published, last_updated=published, verification="verified",
                  meta={"publisher": self.info.name, "publisher_country": self.info.country, "language": self.language, "cves": cves[:40]})
        pub = Ent("organisation", f"agency:{self.info.id}", self.info.name, self.info.description, verification="verified",
                  meta={"role": "publisher", "url": self.info.url})
        rels = [Rel(adv, pub, "associated_with", "observed", 0.99, "Published by this agency.", published)]
        rels += [Rel(adv, vulnerability(c, meta={"cve": c}), "related_to", "observed", 0.95, "The advisory names this flaw.", published) for c in cves[:40]]
        if self.info.country:
            rels.append(Rel(pub, country(self.info.country), "operates_in", "observed", 0.99, None, published))
        ev = Ev(link, item["title"], "official_advisory", "verified", body or None, published, self.language)
        yield Record(link, item, [adv, pub], ev, rels=rels)


def first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s", text)[0]


def news_incident(url: str, title: str, text: str, published, source: str, language: str = "en") -> tuple[Ent, list[Rel]]:
    both = f"{title}. {text}"
    kinds = [k for k, p in KINDS.items() if re.search(p, both, re.I)] or ["intrusion"]
    # The opening says where it happened. Later paragraphs often name other countries as background.
    opening = f"{title}. {first_sentence(text)}"
    places = find_countries(opening)[:4]
    sectors = (find_sectors(opening) or find_sectors(both))[:2]
    inc = Ent("incident", f"news:{url.split('?')[0].rstrip('/')}", title, text or None, first_seen=published, last_updated=published,
              meta={"date_precision": "day", "kinds": kinds, "countries": [i for i, _ in places], "sectors": [s for s, _ in sectors],
                    "language": language, "place_meaning": "named_in_report", "outlet": source, "recent": True})
    rels = [Rel(inc, country(i), "targets", "inferred", 0.55, f"The report says “{w}”. KASKAD matched the word; the outlet did not tag a location.",
                published) for i, w in places]
    rels += [Rel(inc, sector(s), "targets", "inferred", 0.5, f"The report says “{w}”.", published) for s, w in sectors]
    rels += [Rel(inc, vulnerability(c, meta={"cve": c}), "related_to", "reported", 0.7, "The report names this flaw.", published)
             for c in dict.fromkeys(x.upper() for x in CVE_RE.findall(both))]
    return inc, rels


class News(Adapter):
    def __init__(self, info: SourceInfo, feed: str):
        self.info, self.feed = info, feed

    def fetch(self, http):
        return parse_feed(get(http, self.feed).content)

    def parse_one(self, item):
        link, title = safe_url(item["link"]), item["title"]
        if not link or not title:
            raise ValueError("entry without a usable link or title")
        text = plain_text(item["body"], 320)
        if NOT_INCIDENT.search(title) or not INCIDENT.search(title):
            return
        inc, rels = news_incident(link, title, re.sub(r"\s*\[(?:…|\.\.\.)\]$", "", text), when(item["date"]), self.info.name)
        ev = Ev(link, title, "news_report", "reported", text, when(item["date"]))
        yield Record(link, item, [inc], ev, rels=rels)


class CertSeDigest(Adapter):
    """CERT-SE's weekly letter lists incidents from the press, each with its outlet, date and link."""

    info = SourceInfo("cert-se-digest", "CERT-SE weekly letter", "https://www.cert.se/", "Incidents from the press, selected each week by Sweden's national CSIRT.",
                      "Public information, linked to source", 24, "SE", "Written in Swedish. KASKAD links to the original outlet, usually in English.")
    feed = "https://www.cert.se/feed/atom.xml"

    def fetch(self, http):
        for entry in parse_feed(get(http, self.feed).content):
            if "veckobrev" not in entry["title"].lower():
                continue
            for block in re.findall(r"<p>(.*?)</p>", entry["body"], re.S):
                links = [safe_url(u) for u in re.findall(r'href="([^"]+)"', block)]
                cites = re.findall(r"\(([^()]{2,60}?),\s*(\d{1,2})/(\d{1,2})\)", block)
                if links and cites and all(links):
                    yield {"text": plain_text(re.split(r"<br\s*/?>\s*\(", block)[0], 700), "links": links, "cites": cites,
                           "letter": entry["link"], "letter_date": entry["date"]}

    @staticmethod
    def headline(url: str, text: str = "") -> str | None:
        """English outlets put the headline in the address. Use it only when it plainly is one."""
        u = urlparse(url)
        if not re.search(r"reuters|bleepingcomputer|therecord|techcrunch|thehackernews|securityweek|theregister|bbc\.co|politico|cyberscoop|darkreading", u.hostname or ""):
            return None
        part = max(u.path.split("/"), key=len).removesuffix(".html")
        words = [w for w in part.split("-") if w]
        if words[-3:] and re.fullmatch(r"\d{4}", words[-3] if len(words) > 2 else ""):
            words = words[:-3]
        if len(words) < 4:
            return None
        # Some addresses are only keywords. Keep those up to the event itself: "rotterdam port cyberattack".
        if not re.search(r"\b(a|after|and|as|by|for|from|in|of|on|over|the|to|was|with|says?|confirms?|hits?|launch\w*|poison\w*|disclos\w*|target\w*)\b", " ".join(words)):
            end = next((i for i, w in enumerate(words) if INCIDENT.search(w)), len(words) - 1)
            words = words[: end + 1]
        # Addresses are lower case. Take the capitals of names from the letter's own text.
        proper = {w.lower(): w for w in re.findall(r"\b[A-ZÅÄÖ][\w-]+", text)} | {
            "ai": "AI", "us": "US", "uk": "UK", "eu": "EU", "fbi": "FBI", "cisa": "CISA", "ddos": "DDoS", "vpn": "VPN", "wordpress": "WordPress",
            "microsoft": "Microsoft", "google": "Google", "cisco": "Cisco", "github": "GitHub", "openai": "OpenAI", "linux": "Linux", "europe": "Europe", "asia": "Asia", "africa": "Africa", "dwp": "DWP", "russian": "Russian", "chinese": "Chinese"}
        places = {r["name"].lower(): r["name"] for r in countries().values()}
        line = re.sub(r"\bu s\b", "us", " ".join(words))
        line = re.sub(r"\bai (led|powered|driven)\b", r"ai-\1", line)
        out = []
        for w in line.split():
            stem = w[:-1] if w.endswith("s") else None
            if stem in places:
                out.append(places[stem] + "'s")
            else:
                out.append(places.get(w) or proper.get(w) or ("AI" + w[2:] if w.startswith("ai-") else w))
        line = " ".join(out)
        return line[0].upper() + line[1:]

    def parse_one(self, item):
        if not INCIDENT.search(item["text"] + " " + " ".join(item["links"])):
            return
        title = self.headline(item["links"][0], item["text"])
        # The letter also covers reports, policy and guidance. Without a headline, ask for words that describe harm done.
        if not (INCIDENT.search(title) if title else HARM.search(first_sentence(item["text"]))):
            return
        outlet, day, month = item["cites"][0]
        letter = when(item["letter_date"])
        if not letter:
            raise ValueError(f"weekly letter without a date: {item['letter']}")
        year = letter.year - (int(month) > letter.month + 1)
        published = when(date(year, int(month), int(day)).isoformat())
        shown, language = (title, "en") if title else (first_sentence(item["text"])[:200], "sv")
        inc, rels = news_incident(item["links"][0], shown, item["text"], published, outlet, language)
        inc.meta |= {"text_language": "sv", "headline_from_address": bool(title) or None}
        ev = Ev(item["links"][0], shown, "news_report", "reported", None, published, language, {"outlet": outlet, "selected_by": "CERT-SE"})
        more = [Ev(item["letter"], "CERT-SE weekly letter", "government_report", "verified", item["text"], letter, "sv")]
        more += [Ev(u, f"Also reported at {(urlparse(u).hostname or '').removeprefix('www.')}", "news_report", "reported", published_at=published)
                 for u in item["links"][1:4]]
        yield Record(slug(item["links"][0])[:200], item, [inc], ev, more, rels)


def agency(id_, name, url, feeds, country_, description, language="en", keep=None, coverage=""):
    return Advisories(SourceInfo(id_, name, url, description, "Public information, linked to source", 24, country_, coverage), feeds, language, keep)


AGENCIES = [
    agency("cert-se", "CERT-SE", "https://www.cert.se/", ["https://www.cert.se/feed/atom.xml"], "SE", "Sweden's national CSIRT, part of NCSC.", "sv", r"^(?!.*veckobrev)"),
    agency("cccs", "Canadian Centre for Cyber Security", "https://www.cyber.gc.ca/en/alerts-advisories",
           ["https://www.cyber.gc.ca/api/cccs/rss/v1/get?feed=alerts_advisories&lang=en"], "CA", "Canada's national authority on cyber security."),
    agency("ncsc-uk", "NCSC United Kingdom", "https://www.ncsc.gov.uk/", ["https://www.ncsc.gov.uk/api/1/services/v1/all-rss-feed.xml"], "GB",
           "The United Kingdom's technical authority for cyber threats."),
    agency("cert-eu", "CERT-EU", "https://cert.europa.eu/", ["https://www.cert.europa.eu/publications/security-advisories-rss"], None,
           "The cybersecurity service for the EU's institutions."),
    agency("cert-fr", "CERT-FR", "https://www.cert.ssi.gouv.fr/", ["https://www.cert.ssi.gouv.fr/feed/"], "FR", "France's national CSIRT, part of ANSSI.", "fr"),
    agency("ncsc-nl", "NCSC Netherlands", "https://advisories.ncsc.nl/", ["https://advisories.ncsc.nl/rss/advisories"], "NL", "The Netherlands' national cyber security centre.", "nl"),
    agency("cert-bund", "CERT-Bund", "https://wid.cert-bund.de/", ["https://wid.cert-bund.de/content/public/securityAdvisory/rss"], "DE",
           "Germany's federal CSIRT, part of BSI.", "de", r"\[(?:hoch|kritisch)\]", "KASKAD keeps advisories rated high or critical."),
    agency("jpcert", "JPCERT/CC", "https://www.jpcert.or.jp/english/", ["https://www.jpcert.or.jp/english/rss/jpcert-en.rdf"], "JP", "Japan's national CSIRT.", "en", r"alert|/at/"),
]
NEWS = [
    News(SourceInfo("the-record", "The Record", "https://therecord.media/", "Cybersecurity news from around the world.", "Headline and summary from the public feed", 6),
         "https://therecord.media/feed"),
    News(SourceInfo("bleepingcomputer", "BleepingComputer", "https://www.bleepingcomputer.com/", "Technology and security news.", "Headline and summary from the public feed", 6),
         "https://www.bleepingcomputer.com/feed/"),
]
