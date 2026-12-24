# Hosting kaskad.cc

Two free services, one address:

| Part | Runs on | Set up by |
| --- | --- | --- |
| Website, and the `/api` pass-through | Cloudflare Workers | `wrangler.jsonc`, `apps/edge/worker.js` |
| API, scheduled updates and database | Neon, Frankfurt | `scripts/deploy_api.py`, `apps/api/uv.lock` |

Docker is not involved. The worker and Redis are only used by the Docker setup.

## API on Neon

You need the [Neon command line](https://neon.com/docs/cli), signed in, and `neon link` run once at the repository root.

1. **Tables.** For a new or changed schema, set `KASKAD_DATABASE_URL` in `.env` to the branch's direct link, then run in `apps/api`: `alembic upgrade head`, and for an empty database `python -m app.ingestion bootstrap`.
2. **API.** `python scripts/deploy_api.py`. The first run writes a new `PROXY_SECRET` to `.env.hosting`, which git ignores. The output ends with the API's address, `invocation_url`. Add `--branch NAME` to try a change on another branch first; it then uses that branch's data.
3. **Updates.** Once only: `neon triggers create --function-slug api --name refresh --cron "0 */3 * * *" --function-path /api/scheduled/refresh`

Changes to the API are not deployed by a push. Run step 2 again. After changing dependencies in `pyproject.toml`, run `uv lock` in `apps/api` first.

## Accounts and waitlist

Neon Auth sends the sign-in codes. Its address reaches the API by itself, and must also be listed under `connect-src` in `apps/web/public/_headers`. Set up once:

1. `neon neon-auth enable --branch production`
2. `neon neon-auth config email-password update --branch production --enabled=false`. Codes only: a password could be set for an address nobody has confirmed.
3. `neon neon-auth domain add https://kaskad.cc --branch production`
4. In [Resend](https://resend.com), verify `kaskad.cc` and make an API key that can only send. Neon's shared sender is meant for testing and is rate-limited, so enter Resend as the custom SMTP server in the Neon console under **Auth**.
5. Add `RESEND_API_KEY` and `WAITLIST_TO`, the address that hears about new entries, to `.env.hosting`. Deploy the API again.

Every waitlist entry is stored first and emailed second. Emails that fail are tried again at the next scheduled update. Entries whose address is not confirmed within an hour are sent marked as such. For the whole list, run in `apps/api`: `python -m app.services.waitlist > waitlist.csv`. That file holds personal data, so keep it out of the repository.

## Website on Cloudflare

1. In **Workers & Pages**, create an application from this repository. Keep the name `kaskad-launch`, leave the build command empty and keep the deploy command `npx wrangler deploy`. Every push to `main` then updates the site.
2. In the Worker's **Settings > Variables and Secrets**, add two secrets: `API_ORIGIN`, the API's address, and `PROXY_SECRET`, the value in `.env.hosting`.
3. In the `kaskad.cc` zone, turn on **SSL/TLS > Edge Certificates > Always Use HTTPS**.

The first deployment connects `kaskad.cc` and creates its DNS record and certificate. Delete any existing CNAME record for `kaskad.cc` first, or that step fails.

Each pull request also gets a preview on its own address, linked from the pull request. A preview shows the website from that branch with live data from `kaskad.cc`, so API changes do not appear in it. Test those with `python scripts/deploy_api.py --branch NAME`.

## Good to know

- The API refuses requests that do not carry the secret, so its own address cannot be used to get around the rate limit. Two paths stay open: `/api/live`, which only says it is running, and `/api/scheduled/refresh`, which accepts Neon's scheduler alone.
- The rate limit is counted in memory, so it is per running copy of the API.
- The API and database sleep when nobody visits and wake on the next request.
- Work started on `localhost:8080` does not appear on `kaskad.cc`. Work saved on `kaskad.cc` before accounts moves into the account when its owner signs in from the same browser.
