# API

Interactive reference: `/api/docs`. All paths start with `/api`.

**Public:** `/live` (no database, for frequent probes), `/health`, `/sources`, `/briefing`, `/world`, `/timeline`, `/sectors`, `/countries/{iso}`, `/incidents`, `/search`, `/ask`, `/entities/{id}`, `/entities/{id}/neighbours`, `/relationships/{id}`, `/graph`, `/path`, `/vulnerabilities`, `/vulnerabilities/field`, `/suppliers`, `/suppliers/{id}/products`, `/scenarios`, `/scenarios/run`, `/export/stix`.

**Accounts:** `GET /account` says whether accounts are on, where to ask for a code and who is signed in. `POST /account/session` trades a Neon Auth session token for the `kaskad_session` cookie; `DELETE` signs out. `DELETE /account` removes the person and everything they made. `POST /waitlist` stores answers about a planned feature; `DELETE` removes all of yours. These answer 404 or do nothing where accounts are off.

**Private:** `/investigations` and `/reports`. With accounts on, they need the `kaskad_session` cookie. Otherwise they need the header `X-Workspace-Key` (32 random bytes, base64url). A record in another workspace answers 404, the same as one that does not exist.

**Operator:** `POST /admin/ingest` with `Authorization: Bearer <KASKAD_ADMIN_TOKEN>`. Off until a token is set.

```sh
curl 'localhost:8080/api/ask?q=What%20is%20happening%20in%20Japan'
curl 'localhost:8080/api/entities/ID/neighbours?types=advisory&states=observed&minConfidence=0.9'
```

Limits: 300 requests a minute per address, 200 neighbours a page, 8 scenario steps.
