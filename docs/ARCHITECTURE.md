# DataPulse architecture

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

## From bytes to a report

`server/main.py` applies request guards, loads the signed-in account and scopes dataset operations to the owner. A transaction stores immutable upload bytes and enqueues the first job together. HTTP 202 means processing is pending. A retry gets a new job and preserves old results. Deleting a dataset cascades through its history. An administrator can read operational totals. Ownership still governs row access.

`server/worker.py` claims a row with a CTE and `FOR UPDATE SKIP LOCKED`. A single statement updates the job, then releases the lock on commit. The worker reads the original, validates it and writes 2,000 entries plus progress per transaction. Only the latest completed attempt can be viewed when the latest state is done. A failure can leave committed batches. A later worker marks stale running jobs failed after ten minutes without a heartbeat. Retries start from the original, not a partially processed file. There is no exactly-once guarantee across retries.

## Input contract

UTF-8 CSV header or keys on every JSON object in a top-level array, in any order:

```csv
transaction_id,customer_id,product,category,country,quantity,unit_price,total_amount,transaction_date,payment_method,order_status
T1,C1,Tea,food,ID,2,12.50,25.00,2025-07-01,Card,Paid
```

`server/clean.py` rejects structural errors for the file. Limits are 20 MiB, 150,000 rows and 250 characters per scalar. Nested values, booleans and null bytes are rejected. Required fields cannot be blank. Blank payment method or order status becomes Unknown. Whitespace is collapsed, category normalized to title case and country uppercased to two letters. This does not validate membership in a country registry. Transaction and customer IDs use letters, digits, underscores or hyphens, up to 64 characters. Dates accept ISO dates and DD/MM/YYYY. Decimal money allows up to two fractional digits and must match integer quantity × unit price. Quantity must be 1–100,000. No currency conversion takes place.

Invalid rows receive reasons before deduplication. A set tracks the first valid occurrence of each case-sensitive transaction ID within the job, even across batch boundaries. Later valid occurrences are duplicates. Quality is accepted rows divided by processed rows. Completeness is 1 − blank cells / (11 × processed rows), measured before optional defaults. Track counts and missing cells separately. The stored original remains untouched. CSV exports escape formula prefixes. JSON exports retain normalized values.

## Query design

`migrations/versions/001.py` defines primary and foreign keys, an owner and creation-time index, job history, queue state, category and partial sales indexes. A lateral join picks the newest job per dataset. Bind parameters hold filter values. The API offers 20-row pages, streaming downloads, category counts, accepted monthly totals and pandas month-to-month differences. Deep OFFSET pages and substring searches can be expensive. The benchmark isolates a selective lookup in a temporary table. Its index is an experiment, separate from the persistent schema.

Batch writes bound insert buffers only. Raw bytes, decoded text, the JSON array and seen-ID set consume memory. For larger inputs, move originals to private object storage, stream the parser and deduplicate in a staging table with a unique key. Consider account quotas, retention, cancellation and worker observability before a shared deployment.
