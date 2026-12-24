# Hosting kaskad.cc

Three free services, one address:

| Part | Runs on | Set up by |
| --- | --- | --- |
| Website, and the `/api` pass-through | Cloudflare Workers | `wrangler.jsonc`, `apps/edge/worker.js` |
| API | Render, Frankfurt | `render.yaml`, `apps/api/Dockerfile` |
| Database | Neon, Frankfurt | `KASKAD_DATABASE_URL` |

## 1. API on Render

1. Choose **New > Blueprint** and connect this repository.
2. When asked for `KASKAD_DATABASE_URL`, paste the database's **direct** link, not the pooled one.
3. When the service is live, note its address (`https://….onrender.com`) and copy `KASKAD_PROXY_SECRET` from its **Environment** page.

## 2. Website on Cloudflare

1. In **Workers & Pages**, create an application from this repository. Keep the name `kaskad-launch`, leave the build command empty and keep the deploy command `npx wrangler deploy`.
2. In the Worker's **Settings > Variables and Secrets**, add two secrets: `API_ORIGIN`, the Render address, and `PROXY_SECRET`, the value copied from Render.
3. In the `kaskad.cc` zone, turn on **SSL/TLS > Edge Certificates > Always Use HTTPS**.

The first deployment connects `kaskad.cc` and creates its DNS record and certificate. Delete any existing CNAME record for `kaskad.cc` first, or that step fails.

## Good to know

- The API refuses requests that do not carry the secret, so its Render address cannot be used to get around the rate limit. Only `/api/live` stays open, for Render's health check.
- Render's free plan sleeps after 15 quiet minutes. The next visitor waits about a minute.
- Nothing here runs the scheduled source updates. They run wherever the worker runs, or with `python -m app.ingestion due`.
- Private work is kept per address. Work started on `localhost:8080` does not appear on `kaskad.cc`.
