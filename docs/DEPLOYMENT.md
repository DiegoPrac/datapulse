# Deploying DataPulse

## Choose the environment

Use the root Dockerfile and compose.yaml for a private local demo. Keep the published port on loopback. For a hosted environment, place the web container behind HTTPS and provide a separate PostgreSQL database. Run a separate long-lived worker from the same image, using the command `python -m server.worker`. It must share DATABASE_URL with the web service. This guide does not create hosted resources.

As checked on 23 December 2026, [Neon plans](https://neon.com/docs/introduction/plans) describe a free PostgreSQL allowance of 100 CU-hours per project per month. Storage, idle suspension and transfer caps matter. [Render free services](https://render.com/docs/free) can spin down when idle and do not provide a free persistent background worker. Keep the whole demo local for predictable no-cost operation. Repeated uploads and benchmark attempts can fill a small database quickly. Verify terms, region, storage, backups and bandwidth before provisioning. A paid worker, always-on compute, larger database or excess traffic can cost money.

## Release checklist

1. Review the latest Actions run and test the exact commit in staging. Build with `docker build -t datapulse:candidate .`. Configure the platform to route to port 8000 or override the startup port. Restrict ingress to the proxy.
2. Provision an empty PostgreSQL 17 database. Require encrypted connections with server identity verification. Use distinct migration and runtime roles with only required permissions. Store DATABASE_URL in the provider's secret manager. Use a direct connection for migrations, and a suitably sized pool at runtime. Keep the database off public ingress.
3. Set APP_ENV to production, APP_ORIGIN to the exact HTTPS origin, SEED_DEMO to no, and omit DEMO_PASSWORD and BENCHMARK_DISPOSABLE. Use a clean production database. Never reuse the test volume.
4. Back up before schema changes and test a restore. Run `alembic upgrade head` once with the migration role. No production seed is required. The development Dockerfile starts by running migrations. Override the production web command with `uvicorn server.main:app --host 0.0.0.0 --port 8000` after the release step. Start the worker after migrations.
5. Configure shared throttling, maximum body size, request timeouts, HTTPS redirects and secure logs. Never log cookies, passwords or input files. Provision any privileged operator separately under an approved access process. Add retention rules, service health checks and alerts.
6. Smoke-test `/openapi.json`, registration, login, owner isolation and logout. Use synthetic files and confirm a queued job completes. If a release fails, stop writers and roll back the image only when schema-compatible. Otherwise restore the verified snapshot into a separate database and switch after validation.

## Troubleshooting

- Connection refused — verify DNS, TLS settings, role and database health. In Compose the hostname is db, not localhost.
- 403 on writes — compare the exact browser origin and required custom header. Check HTTPS termination. Avoid wildcard CORS.
- Missing demo users — check the local seed flag and password before first boot. Existing accounts are never overwritten.
- Stalled jobs — check worker logs, pending migrations and queue state. A stale heartbeat is marked failed by an active worker. Retry after correcting the cause.
- Startup failures — inspect `docker compose logs --tail 80` privately. Redact secrets before reporting an error.
