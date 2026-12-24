# Contributing

Thank you for looking. You do not have to write code to help.

## Good places to start

| If you | Try |
| --- | --- |
| Know your country's security agency | Add its public feed. See [Add a national agency](docs/ingestion.md#add-a-national-agency) |
| Speak another language | Interface text is in `apps/web/src/lib/words.ts` and beside each component. There is no translation layer yet, so open an issue and help shape it |
| Spotted a wrong record | Open an issue with **A record is wrong** |
| Know of published dependency data | Tell us where. Real "what relies on what" data is the scarcest thing here |
| Use Firefox, Safari or a screen reader | Try each page and report what breaks |
| Have a graphics card | Measure the globe and the graph. Current figures come from a machine without one |

Issues marked `good first issue` are small and explained.

## Set up

You need Docker, Python 3.12 and Node 22 or newer.

```sh
docker compose up -d db redis

cd apps/api
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
python -m app.ingestion bootstrap   # loads the stored dataset
uvicorn app.main:app --port 8017 --reload
```

In a second terminal:

```sh
cd apps/web
npm ci
npm run dev                     # http://localhost:5173
```

The database listens on port 5439 and Redis on 6389, so they do not clash with ones you already run. Tests use their own database, `kaskad_test`.

To use a hosted PostgreSQL such as Neon, set `KASKAD_DATABASE_URL` in `.env` at the repository root. The API, the migrations and Docker Compose all read it. Tests ignore it and stay on the local server.

## Before you open a pull request

```sh
cd apps/api && ruff check app tests && pytest
cd apps/web && npm run typecheck && npm test
```

- Open an issue first for anything larger than a fix, so nobody works on the same thing twice.
- Add a test that fails without your change.
- Keep one subject per pull request.
- For anything visible, attach a picture at desktop and phone width.

## Three rules

1. **Every statement needs a source.** A link without evidence cannot be stored as observed or reported.
2. **Guesses are marked as guesses.** A word matched in a headline is inferred, however obvious it looks.
3. **Nothing invented may look real.** Practice data is labelled wherever it appears.

## Writing and design

Write for someone who has never worked in security. Use short sentences and common words, and explain an abbreviation or leave it out.

The interface has one visual idea: the line. Before you add a colour, an icon or a box, ask whether a line can say it. Red is only for flaws attackers use. Amber is only for warnings about the data itself.

## Conduct and security

Everyone here follows the [code of conduct](CODE_OF_CONDUCT.md). Report security problems [privately](SECURITY.md), never in an issue.
