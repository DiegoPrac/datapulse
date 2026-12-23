import json
import time
from itertools import islice

from sqlalchemy import text

from .clean import classify, decode
from .db import engine, query, run

CLAIM = """
WITH candidate AS (
 SELECT id FROM jobs WHERE state='queued' ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1
)
UPDATE jobs SET state='running', started=now(), heartbeat=now(), log='Validating batches'
FROM candidate WHERE jobs.id=candidate.id RETURNING jobs.id, jobs.dataset
"""
INSERT = text("""INSERT INTO entries(job,seq,tx,category,day,amount,row_data,reason)
 VALUES(:job,:seq,:tx,:category,CAST(:day AS date),CAST(:amount AS numeric),CAST(:record AS jsonb),:reason)""")


def process(job: int, dataset: int):
    src = query("SELECT original,format FROM datasets WHERE id=:id", id=dataset)[0]
    rows = decode(bytes(src["original"]), src["format"])
    seen: set[str] = set()
    count = invalid = duplicates = missing = 0
    while batch := list(islice(rows, 2000)):
        values = []
        for row in batch:
            item, reason, blanks = classify(row, seen)
            count += 1
            invalid += int(reason not in ("", "duplicate"))
            duplicates += int(reason == "duplicate")
            missing += blanks
            values.append(
                dict(
                    job=job,
                    seq=count,
                    tx=item["transaction_id"],
                    category=item["category"],
                    day=None if reason else item["transaction_date"],
                    amount=None if reason else item["total_amount"],
                    record=json.dumps(item),
                    reason=reason,
                )
            )
        with engine.begin() as c:
            c.execute(INSERT, values)
            result = c.execute(
                text("""UPDATE jobs SET processed=:n,invalid=:bad,duplicates=:dupes,missing=:missing,
                heartbeat=now() WHERE id=:id AND state='running' RETURNING id"""),
                dict(n=count, bad=invalid, dupes=duplicates, missing=missing, id=job),
            )
            if result.scalar() is None:
                raise RuntimeError("Job expired")
    run(
        "UPDATE jobs SET state='done',finished=now(),log='Validation and deduplication complete' WHERE id=:id AND state='running'",
        id=job,
    )


def once():
    run("""UPDATE jobs SET state='failed', finished=now(), log='Worker timeout. Retry from source.'
        WHERE state='running' AND heartbeat < now() - interval '10 minutes'""")
    claimed = query(CLAIM)
    if not claimed:
        return False
    job = claimed[0]
    try:
        process(job["id"], job["dataset"])
    except Exception as exc:
        run(
            "UPDATE jobs SET state='failed',finished=now(),log=:error WHERE id=:id",
            error=type(exc).__name__ + ": check schema and encoding before retrying.",
            id=job["id"],
        )
    return True


if __name__ == "__main__":
    while True:
        if not once():
            time.sleep(1)
