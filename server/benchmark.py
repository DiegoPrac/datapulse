"""Run on a disposable local or CI database after migrations. No production data required."""

import os
import platform
from pathlib import Path
from statistics import median
from time import perf_counter
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from .clean import decode, normalize
from .db import engine, query
from .generate import generate
from .main import app
from .worker import once

LOOKUP = "SELECT * FROM sample_entries WHERE job=1 AND tx='T012345'"
GROUP = """WITH monthly AS (
 SELECT date_trunc('month', day) AS m, sum(amount) AS volume
 FROM sample_entries WHERE reason='' GROUP BY 1
) SELECT m,volume,lag(volume) OVER (ORDER BY m) AS prior FROM monthly ORDER BY m"""
INDEX = "CREATE INDEX lookup_idx ON sample_entries(job,tx)"
times: dict[str, list[float]] = {}


def timed(label, fn):
    start = perf_counter()
    result = fn()
    times.setdefault(label, []).append(1000 * (perf_counter() - start))
    return result


def run():
    if os.getenv("APP_ENV") != "local" or os.getenv("BENCHMARK_DISPOSABLE") != "yes":
        raise SystemExit("Use an isolated test database and BENCHMARK_DISPOSABLE=yes")
    data = generate()
    c = TestClient(app, headers={"X-Pulse": "1"})
    user = {"email": str(uuid4()) + "@example.test", "password": str(uuid4())}
    assert c.post("/api/auth/register", json=user).is_success
    for _ in range(3):

        def upload():
            return c.post("/api/datasets", files={"file": ("bench.csv", data)}).json()[
                "id"
            ]

        did = timed("Import and enqueue", upload)
        assert timed("Worker including PostgreSQL writes", once)
        path = f"/api/datasets/{did}"
        job = c.get(path + "/report").json()[0]
        assert job["state"] == "done" and job["processed"] == 100000, job
        assert (job["accepted"], job["duplicates"], job["invalid"]) == (
            91745,
            2548,
            5707,
        )
        parsed = timed(
            "CSV parse and shape validation", lambda: list(decode(data, "csv"))
        )
        clean = timed(
            "Normalization and field checks", lambda: [normalize(r) for r in parsed]
        )

        def dedupe():
            seen = set()
            for item, errors, _ in clean:
                if not errors:
                    seen.add(item["transaction_id"])
            return len(seen)

        assert timed("Valid ID deduplication", dedupe) == job["accepted"]
        parsed.clear()
        clean.clear()
    api = path + "/rows?status=clean"
    assert c.get(api).is_success
    for _ in range(5):
        assert timed("GET clean page + analytics", lambda: c.get(api)).is_success
    plans = []
    with engine.begin() as conn:
        conn.execute(
            text("""CREATE TEMP TABLE sample_entries AS
            SELECT 1 AS job,seq,tx,day,amount,reason,category,row_data FROM entries WHERE job=:id"""),
            {"id": job["id"]},
        )
        for stage, sql in [
            ("Lookup before", LOOKUP),
            ("Lookup after", LOOKUP),
            ("Aggregation", GROUP),
        ]:
            if stage == "Lookup after":
                conn.execute(text(INDEX))
            conn.execute(text("ANALYZE sample_entries"))
            warm = conn.execute(text(sql)).all()
            assert len(warm) == (12 if stage == "Aggregation" else 1)
            for _ in range(7):
                plan = conn.execute(
                    text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql)
                ).scalar_one()[0]
                times.setdefault(stage, []).append(plan["Execution Time"])
            result = conn.execute(text("EXPLAIN (ANALYZE, BUFFERS) " + sql))
            plans.append(
                "### "
                + stage
                + "\n\n```sql\n"
                + sql
                + "\n```\n\n```text\n"
                + "\n".join(row[0] for row in result)
                + "\n```"
            )
    version = query("select version() as v")[0]["v"]
    out = f"""# DataPulse benchmark

100,000 synthetic transactions • seed 2408 • {len(data):,} bytes per CSV. Three independent uploads to one disposable database. Each produced **{job["accepted"]:,} accepted**, **{job["invalid"]:,} invalid**, **{job["duplicates"]:,} duplicate** rows and {job["missing"]:,} missing cells.

{platform.system()} {platform.release()} / {platform.machine()} / {os.cpu_count()} logical CPUs / Python {platform.python_version()} / {version}

[Verification run](https://github.com/DiegoPrac/datapulse/actions/runs/{os.getenv("GITHUB_RUN_ID", "")})

| Operation | Median ms | Runs (ms) |
|---|---:|---|
"""
    for name, values in times.items():
        out += (
            f"| {name} | {median(values):.3f} | "
            + ", ".join(f"{n:.3f}" for n in values)
            + " |\n"
        )
    out += (
        """
## Method and limits

The worker includes parsing, cleaning, deduplication, batched writes and status updates. The three isolated Python passes separately materialize lists for measurement. Do not sum their time with the worker. Import includes authenticated upload, original storage and job creation. API timings use FastAPI TestClient, a warm session and no external network. The page returns up to 20 accepted rows plus grouped statistics.

The lookup uses one materialized temporary copy of the latest 100,000 entries, a constant job key and identical SQL and rows before and after indexing. Both variants run ANALYZE and one warm-up, then seven server execution times. An extra plan below shows buffers. Index build time, planner time and write overhead are excluded. Order, shared runner load and cache state can bias results. A selective lookup cannot establish general speedups. The production schema already has other indexes.

```sql
"""
        + INDEX
        + "\n```\n\n"
        + "\n\n".join(plans)
    )
    Path("docs").mkdir(exist_ok=True)
    Path("docs/BENCHMARK_RESULTS.md").write_text(out, encoding="utf8")
    print(out[:1400])


if __name__ == "__main__":
    run()
