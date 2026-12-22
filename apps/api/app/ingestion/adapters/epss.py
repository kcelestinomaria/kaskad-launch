from ..base import Adapter, Ev, Record, SourceInfo, get, when
from .common import vulnerability


class Epss(Adapter):
    needs_known = True
    info = SourceInfo(
        "first-epss", "FIRST Exploit Prediction Scoring System", "https://www.first.org/epss/",
        "A daily statistical estimate of how likely a flaw is to be used in attacks anywhere in the next 30 days.",
        "Free to use with attribution to FIRST", 24, None,
        "An estimate about the whole internet. It says nothing about whether a particular organisation will be attacked.")

    def fetch(self, http):
        cves = self.known_cves
        for i in range(0, len(cves), 100):
            yield from get(http, "https://api.first.org/data/v1/epss", params={"cve": ",".join(cves[i : i + 100])}).json()["data"]

    def parse_one(self, row):
        score, pct = float(row["epss"]), float(row["percentile"])
        if not (0 <= score <= 1 and 0 <= pct <= 1):
            raise ValueError(f"{row['cve']}: EPSS outside 0..1")
        day = when(row["date"])
        v = vulnerability(row["cve"], verification="verified", meta={"epss": {"score": score, "percentile": pct, "date": row["date"]}})
        ev = Ev(f"https://api.first.org/data/v1/epss?cve={row['cve']}", f"EPSS estimate for {row['cve']}", "technical_record",
                "verified", f"Estimated chance of exploitation somewhere in the next 30 days: {score:.1%}.", day)
        yield Record(row["cve"], row, [v], ev)
