# DataPulse

[![Verify](https://github.com/DiegoPrac/datapulse/actions/workflows/check.yml/badge.svg)](https://github.com/DiegoPrac/datapulse/actions/workflows/check.yml) [![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-336791)](https://www.postgresql.org/docs/17/) [![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178c6)](tsconfig.json)

**Transform raw data into actionable insights.** An asynchronous transaction validator and reporting dashboard with reproducible PostgreSQL experiments.

![DataPulse running at 1366 pixels](screenshots/1366.jpg)

[Phone](screenshots/390.jpg) · [Tablet](screenshots/768.jpg) · [Desktop](screenshots/1920.jpg) · [Compact](screenshots/360.jpg) · [Deployment](docs/DEPLOYMENT.md) · [Learning guide in Indonesian](LEARNING_GUIDE_ID.md) · [Interview practice](INTERVIEW_PREPARATION_ID.md)

## Problem and approach

Raw sales files can count the same sale twice or silently lose malformed rows. DataPulse retains the input and separates accepted, duplicate and invalid rows before charting sales.

- Import CSV or JSON, inspect progress and job history, rename or remove datasets and retry a failed job.
- Compare counts, inspect field errors and missing cells, search, sort and page through results. Choose clean rows for accepted-only exports.
- Inspect interactive trends, download filtered CSV or JSON and export the processing report. Admins can inspect job counts.

**Stack** · FastAPI, Python 3.12, SQLAlchemy Core, psycopg, Alembic, PostgreSQL 17, pandas, Argon2, React, TypeScript, Vite, Tailwind CSS and Recharts.

**Code map** · `src/` holds the API client and UI, `server/` contains routes, worker, rules and experiments, `migrations/` defines storage and `tests/` contains pytest and Playwright suites.

## Architecture and data model

```mermaid
flowchart LR
  UI[React dashboard] -->|cookie and HTTP| API[FastAPI]
  API -->|dataset + job| DB[(PostgreSQL)]
  DB -->|claim queued job| W[Python worker]
  W --> C[Validate and normalize]
  C -->|commit batches| DB
  DB -->|filtered aggregates| API
```

```mermaid
erDiagram
  accounts ||--o{ sessions : authenticates
  accounts ||--o{ datasets : owns
  datasets ||--o{ jobs : records
  jobs ||--o{ entries : produces
```

[Architecture, data rules and trade-offs](docs/ARCHITECTURE.md)

## Run locally

Install Docker with Compose v2 and Git. Use Linux containers on Windows 11. With a source archive, open the extracted project folder and skip cloning.

```sh
git clone https://github.com/DiegoPrac/datapulse.git
cd datapulse
```

Copy `.env.example` to `.env` with `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` on Linux. Set the variables before starting. Never commit this file.

| Setting | Local value or purpose |
|---|---|
| DB_PASSWORD | Generate a unique random hex string of at least 32 characters. Compose builds the private database URL. |
| APP_ORIGIN | http://localhost:8000 with no trailing slash |
| APP_ENV | local for private testing, production for a hosted deployment |
| SEED_DEMO | no by default. Choose yes for both local demo roles. |
| DEMO_PASSWORD | A different random local-only password of 16–64 ASCII characters when seeding demo accounts |
| DATABASE_URL | Outside Compose only, a PostgreSQL URL for a fresh dedicated database |
| BENCHMARK_DISPOSABLE | Set to yes only for a dedicated benchmark database. |

```sh
docker compose config -q
docker compose up --build -d
docker compose logs -f web
```

Open [localhost](http://localhost:8000). The web container runs `alembic upgrade head && python -m server.seed` before serving requests. The named volume survives `docker compose down`. Seeds are idempotent for existing records and do not reset account passwords. Enabling a seed does not remove old demo accounts when you disable it. Never promote a demo database to production.

With local demo seeding enabled, sign in as `user@example.test` or `admin@example.test` with the password you set. Click Try sample data and wait for the worker. The screenshot uses 5,000 synthetic rows. Open History for the report and filter to clean before exporting.

## API

See [Swagger UI](http://localhost:8000/docs) and [OpenAPI](http://localhost:8000/openapi.json). Browser writes need a matching origin and `X-Pulse: 1`. Add that header to any client. Use the dashboard or the same-origin console for authenticated writes. Example after login:

```js
const r = await fetch('/api/sample', {
  method:'POST', headers:{'X-Pulse':'1'}, body:''
})
const {id} = await r.json() // 202, identifier assigned by PostgreSQL
console.log(await (await fetch('/api/datasets/'+id+'/report')).json())
```

| Path under /api | Behavior |
|---|---|
| POST auth/register, auth/login | JSON email and password. Returns email and sets the session cookie |
| POST logout | End this session |
| POST datasets | Multipart field file, CSV or JSON. Returns 202 with id |
| GET datasets | Account and list of latest job states |
| PATCH or DELETE datasets/{id} | Rename using JSON name or delete owned data and history |
| POST datasets/{id}/retry | Queue another attempt when idle |
| GET datasets/{id}/report | Job history with accepted, invalid, duplicates, missing, quality and completeness |
| GET datasets/{id}/rows | q, category, status (all, clean, invalid, duplicate), page, sort (source, amount, recent), export (preview, csv, json) |
| GET admin | Admin-only job counts by state |

For example, `GET /api/datasets/1/rows?status=clean&page=1&sort=recent` returns rows, stats, categories and trend for a completed owned dataset. Errors include 401 when signed out, 404 for an unavailable dataset, 409 for a busy retry, 413 for size limits, 415 for unsupported extensions and 422 for invalid request fields. File content errors surface later in the job report.


## Verify from source

Use a **fresh isolated PostgreSQL 17 database** per run, Node.js 24 and npm, plus Python 3.12 in an activated virtual environment. Export `DATABASE_URL`, `APP_ORIGIN`, `APP_ENV=local`, `SEED_DEMO=yes` and a new `DEMO_PASSWORD` in the shell. Compose variables are not automatically exported to your terminal. Leave the web port free and stop competing workers. These checks create test records.

```sh
npm ci
python -m pip install -r requirements.lock
alembic upgrade head
python -m server.seed
ruff check server tests
mypy server
pytest -q
npm run lint
npm run build
npx playwright install chromium
# Start python -m server.worker in a second terminal with the same environment now.
npm run e2e
```

Five pytest cases and a browser scenario cover rule validation, authorization, imports, job failures, reports and exports. Run the worker only after pytest. A separate Compose job checks the container stack. GitHub Actions runs verification on Linux. Browser screenshots are artifacts. A successful build does not publish an application.

## Reproduce the benchmark

The [recorded results and query plans](docs/BENCHMARK_RESULTS.md) cover three 100,000-row uploads with seed 2408. Per upload there were 91,745 accepted, 5,707 invalid and 2,548 duplicate rows. Median worker duration was 5.854 seconds. A selective warm lookup on a temporary table measured 8.221 ms before and 0.012 ms after a dedicated index. This comparison excludes index creation and network time.

On another empty database, apply migrations, stop the worker, set `APP_ENV=local` and `BENCHMARK_DISPOSABLE=yes` in your shell and run `python -m server.benchmark`. It creates its own synthetic data and overwrites the local results file. To create a standalone CSV for the UI, run `python -m server.generate` in an empty working copy. It writes `transactions.csv`.

## Decisions and limits

PostgreSQL stores jobs and immutable input together to avoid a second queue service. Batched inserts limit write buffers, but JSON and deduplication consume memory. The service is designed for moderate single-file imports. Large files, simultaneous retries, deep pagination and shared environments need further load tests. Future improvements include streaming input, per-account quotas and a retention policy.

## Deployment and authorship

Build from the Dockerfile, provision PostgreSQL and follow the [deployment checklist](docs/DEPLOYMENT.md). No hosted app is advertised.

Diego Valentino Augusta · [GitHub](https://github.com/DiegoPrac) · Independent student portfolio project. AI assisted with design, implementation, tests and documentation. See [AI assistance](AI_ASSISTANCE.md), [contributing](CONTRIBUTING.md), [security](SECURITY.md) and [rights](LICENSE). Dependencies and credited assets retain their own licenses.
