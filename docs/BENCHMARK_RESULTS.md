# DataPulse benchmark

100,000 synthetic transactions • seed 2408 • 6,087,746 bytes per CSV. Three independent uploads to one disposable database. Each produced **91,745 accepted**, **5,707 invalid**, **2,548 duplicate** rows and 3,295 missing cells.

Linux 7.0.0-1024-azure / x86_64 / 4 logical CPUs / Python 3.12.16 / PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit

[Verification run](https://github.com/DiegoPrac/datapulse/actions/runs/51260942787)

| Operation | Median ms | Runs (ms) |
|---|---:|---|
| Import and enqueue | 129.671 | 140.257, 129.671, 116.360 |
| Worker including PostgreSQL writes | 5854.198 | 5875.084, 5830.262, 5854.198 |
| CSV parse and shape validation | 546.172 | 546.172, 545.193, 556.898 |
| Normalization and field checks | 1130.601 | 1206.166, 1108.339, 1130.601 |
| Valid ID deduplication | 22.344 | 22.629, 22.344, 21.734 |
| GET clean page + analytics | 153.468 | 154.389, 153.835, 153.468, 153.104, 152.723 |
| Lookup before | 8.221 | 8.238, 8.221, 8.241, 8.212, 8.199, 8.223, 8.173 |
| Lookup after | 0.012 | 0.018, 0.012, 0.012, 0.011, 0.012, 0.011, 0.011 |
| Aggregation | 35.550 | 35.861, 35.550, 35.425, 35.412, 35.452, 35.603, 35.802 |

## Method and limits

The worker includes parsing, cleaning, deduplication, batched writes and status updates. The three isolated Python passes separately materialize lists for measurement. Do not sum their time with the worker. Import includes authenticated upload, original storage and job creation. API timings use FastAPI TestClient, a warm session and no external network. The page returns up to 20 accepted rows plus grouped statistics.

The lookup uses one materialized temporary copy of the latest 100,000 entries, a constant job key and identical SQL and rows before and after indexing. Both variants run ANALYZE and one warm-up, then seven server execution times. An extra plan below shows buffers. Index build time, planner time and write overhead are excluded. Order, shared runner load and cache state can bias results. A selective lookup cannot establish general speedups. The production schema already has other indexes.

```sql
CREATE INDEX lookup_idx ON sample_entries(job,tx)
```

### Lookup before

```sql
SELECT * FROM sample_entries WHERE job=1 AND tx='T012345'
```

```text
Seq Scan on sample_entries  (cost=0.00..5724.00 rows=1 width=301) (actual time=1.067..8.251 rows=1 loops=1)
  Filter: ((job = 1) AND (tx = 'T012345'::text))
  Rows Removed by Filter: 99999
  Buffers: local read=4224
Planning Time: 0.019 ms
Execution Time: 8.259 ms
```

### Lookup after

```sql
SELECT * FROM sample_entries WHERE job=1 AND tx='T012345'
```

```text
Index Scan using lookup_idx on sample_entries  (cost=0.42..8.44 rows=1 width=301) (actual time=0.006..0.007 rows=1 loops=1)
  Index Cond: ((job = 1) AND (tx = 'T012345'::text))
  Buffers: local hit=4
Planning Time: 0.023 ms
Execution Time: 0.012 ms
```

### Aggregation

```sql
WITH monthly AS (
 SELECT date_trunc('month', day) AS m, sum(amount) AS volume
 FROM sample_entries WHERE reason='' GROUP BY 1
) SELECT m,volume,lag(volume) OVER (ORDER BY m) AS prior FROM monthly ORDER BY m
```

```text
WindowAgg  (cost=6412.46..6418.81 rows=365 width=72) (actual time=35.354..35.360 rows=12 loops=1)
  Buffers: local read=4224
  ->  Sort  (cost=6412.42..6413.33 rows=365 width=40) (actual time=35.350..35.351 rows=12 loops=1)
        Sort Key: (date_trunc('month'::text, (sample_entries.day)::timestamp with time zone))
        Sort Method: quicksort  Memory: 25kB
        Buffers: local read=4224
        ->  HashAggregate  (cost=6390.50..6396.89 rows=365 width=40) (actual time=35.341..35.345 rows=12 loops=1)
              Group Key: date_trunc('month'::text, (sample_entries.day)::timestamp with time zone)
              Batches: 1  Memory Usage: 37kB
              Buffers: local read=4224
              ->  Seq Scan on sample_entries  (cost=0.00..5932.25 rows=91650 width=13) (actual time=0.009..23.715 rows=91745 loops=1)
                    Filter: (reason = ''::text)
                    Rows Removed by Filter: 8255
                    Buffers: local read=4224
Planning Time: 0.058 ms
Execution Time: 35.380 ms
```