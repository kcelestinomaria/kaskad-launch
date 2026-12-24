# Security

## Private work

**On kaskad.cc**, private work belongs to an account. Neon Auth emails a six-digit code and the API trades the result, once, for its own cookie, which scripts cannot read and which lasts 60 days. The server stores the cookie's SHA-256 only. There are no passwords, and password sign-up must stay off in Neon Auth: it would let someone register another person's address first. Deleting an account removes its investigations, reports and waitlist answers.

**On a server without `KASKAD_AUTH_URL`** there are no accounts. Each browser makes a random 256-bit key and keeps it in local storage; the server stores only its SHA-256. Whoever holds the key can open the workspace. If the browser's storage is cleared, the work cannot be recovered. Export reports you want to keep.

## Opening it to a network

By default KASKAD listens on your own computer only. Before you set `KASKAD_BIND`:

- put a reverse proxy with TLS and sign-in in front of it, because private work travels with its key;
- change `POSTGRES_PASSWORD`;
- know that behind another proxy all visitors share one rate limit, unless you configure nginx's `real_ip` module.

The public site at kaskad.cc is set up as described in [hosting.md](hosting.md). It uses TLS. Anyone can read the public records; private work needs an account.

## Untrusted text

Everything from a source is treated as hostile. Markup is removed before storage, only http and https links are kept, XML is parsed without entities, and pages run under a Content Security Policy that allows no outside scripts or connections. Links to leak sites and attackers' channels are dropped.

For the optional model, source text is fenced as data and cannot close its own fence, the tools are read-only, and unsupported sentences are removed. Turning a model on sends your questions and the matching records to the server you configure.

## Not included

KASKAD contains no scanning, exploitation or credential handling. It has no roles or shared workspaces.
