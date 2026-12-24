# Data model

| Table | Holds |
| --- | --- |
| `sources` | Who publishes, licence, interval, last success |
| `entities` | One row per thing: 16 types, with a stable id made from type and key |
| `evidence` | One document about one entity: link, title, excerpt, dates, kind |
| `relationships` | A typed link with its certainty, confidence, reason, source and evidence |
| `raw_records` | The upstream original and its hash, for incremental updates |
| `ingestion_runs` | Every attempt, with counts and errors |
| `investigations`, `investigation_items`, `findings`, `reports` | Private work, tied to a workspace hash |
| `sessions` | Signed-in browsers, by cookie digest |
| `waitlist` | Answers from people who want a planned feature, and whether their address is confirmed |
| `audit_log` | Creation, deletion and export of private work, and operator actions |

## Rules the database enforces

- Confidence lies between 0 and 1. Types and certainty come from fixed lists.
- An observed or reported relationship cannot be stored without evidence or a source reference.

## Certainty and confidence

They answer different questions. Certainty says what kind of knowledge a link is: observed, reported, inferred or hypothetical. Confidence says how far to trust the source of it, and is set by the adapter for that kind of record. It is not a probability.

## Merging

Ids are the same on every installation. A fuller record never loses its name or text to a bare mention. When a source corrects a record, links it no longer supports are removed. Two press reports about what may be one event are never merged; they get an inferred link.
