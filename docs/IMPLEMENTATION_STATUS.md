# Implementation status

| Area | State |
| --- | --- |
| Foundation: containers, schema, migrations, shell | Done |
| Ingestion: 19 sources including the practice region, incremental, visible failures | Done |
| Overview: globe, timeline, briefing, countries | Done |
| Graph: explore, filter, find, expand, export | Done |
| Search and questions | Done |
| Exposure and infrastructure | Done |
| Scenarios | Done |
| Investigations and reports | Done |
| Optional language model | Done; tested with a stand-in server only |
| Accounts by email code | Done, on servers with Neon Auth |
| Roles, sharing, alerts, own inventory | Not started, waitlist open |
| MISP and OpenCTI, own inventories | Not started |
| Translation of the interface or of sources | Not started |

## Measured

On a Windows 11 machine without a graphics card, December 2026.

| Requirement | Target | Result |
| --- | --- | --- |
| Live public sources | 5 | 18 |
| Entity types | 10 | 13 in use, 16 supported |
| Evidence-linked relationships | 1,000 | over 36,000 |
| Traversal of 1,023 products | under 2 s | 0.33 s |
| Answer to a question | | 0.1 to 0.7 s |
| Test coverage, API | 80% | 91% |
| Empty machine to usable, images built | | under 1 minute |
