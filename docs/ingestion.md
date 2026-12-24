# Ingestion

The worker wakes every three hours and updates sources that are due. On [kaskad.cc](hosting.md), Neon’s scheduler does this instead. Sources are read side by side and written one at a time. One bad record is logged and skipped; one failing source does not stop the rest. Both are shown on the Sources page.

| Source | Provides | Terms |
| --- | --- | --- |
| CISA Known Exploited Vulnerabilities | Flaws confirmed in attacks | CC0 1.0 |
| US National Vulnerability Database | Technical records and severity | Public domain |
| FIRST EPSS | Estimated likelihood of use | Free with attribution |
| MITRE ATT&CK | Groups, campaigns, tools, methods | Free with attribution |
| EuRepoC 1.2 | Incidents worldwide, 2000 to April 2024 | CC BY 4.0 |
| CISA Log4j list | Products containing Log4j | CC0 1.0 |
| CISA industrial advisories (CSAF) | Warnings about industrial equipment | Public domain |
| CERT-SE, CCCS, NCSC-UK, CERT-EU, CERT-FR, NCSC-NL, CERT-Bund, JPCERT/CC | National warnings | Public information, linked |
| CERT-SE weekly letter | Incidents selected from the press | Public information, linked |
| The Record, BleepingComputer | Current incidents | Headline and summary from the public feed |
| Natural Earth | Country outlines | Public domain |

This product uses the NVD API but is not endorsed or certified by the NVD. ATT&CK is © The MITRE Corporation.

## Commands

Run in `apps/api`, or with `docker compose exec worker` in front.

```sh
python -m app.ingestion due                  # update what is due
python -m app.ingestion run [source ...]     # update now
python -m app.ingestion run --force          # re-read unchanged records, after an adapter changes
python -m app.ingestion reparse source ...   # the same from stored originals, without the network
python -m app.ingestion snapshot             # write data/demo/snapshot.jsonl.gz
```

The snapshot leaves out press summaries, because those belong to their outlets.

## Add a national agency

An agency that publishes RSS or Atom needs one entry in `AGENCIES`, in `app/ingestion/adapters/feeds.py`:

```python
agency("cert-xx", "CERT-XX", "https://cert.example/", ["https://cert.example/feed.xml"], "XX", "Who they are, in one sentence.", "en"),
```

Then run `python -m app.ingestion run cert-xx` and look at the Sources page. The last two optional fields are the language and a pattern for the titles to keep.

## Add another kind of source

1. Write an `Adapter` in `app/ingestion/adapters`: `fetch` yields upstream items, `parse_one` turns one into `Record`s. Raise on a malformed item.
2. Pass text through `plain_text` and links through `safe_url`.
3. Choose certainty honestly. A word matched in prose is `inferred`.
4. Add it to `registry()` and add a sample to `tests/samples.py`.

Respect the publisher. KASKAD identifies itself, honours `Retry-After` and does not work around refusals. CISA's alert pages refuse automated readers, so KASKAD uses the repository CISA publishes for machines.
