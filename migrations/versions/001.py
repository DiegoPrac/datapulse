from alembic import op

revision = "001"
down_revision = None


def upgrade():
    for statement in SCHEMA.split(";"):
        if statement.strip():
            op.execute(statement)


def downgrade():
    raise RuntimeError("Restore an authorized snapshot to roll back safely")


SCHEMA = """
CREATE TABLE accounts (
 id serial PRIMARY KEY, email text UNIQUE NOT NULL, secret text NOT NULL,
 admin boolean NOT NULL DEFAULT false);
CREATE TABLE sessions (
 token text PRIMARY KEY, owner int NOT NULL REFERENCES accounts ON DELETE CASCADE,
 expires timestamptz NOT NULL);
CREATE TABLE datasets (
 id serial PRIMARY KEY, owner int NOT NULL REFERENCES accounts ON DELETE CASCADE,
 name text NOT NULL, format text NOT NULL CHECK(format IN ('csv','json')),
 original bytea NOT NULL, created timestamptz NOT NULL DEFAULT now());
CREATE INDEX owner_recent ON datasets(owner,created DESC);
CREATE TABLE jobs (
 id serial PRIMARY KEY, dataset int NOT NULL REFERENCES datasets ON DELETE CASCADE,
 state text NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','running','failed','done')),
 started timestamptz, finished timestamptz, heartbeat timestamptz,
 processed int NOT NULL DEFAULT 0, invalid int NOT NULL DEFAULT 0,
 duplicates int NOT NULL DEFAULT 0, missing int NOT NULL DEFAULT 0,
 log text NOT NULL DEFAULT 'Waiting for a worker');
CREATE INDEX job_history ON jobs(dataset,id DESC);
CREATE INDEX queue ON jobs(state,id);
CREATE TABLE entries (
 job int NOT NULL REFERENCES jobs ON DELETE CASCADE, seq int NOT NULL,
 tx text NOT NULL, category text NOT NULL, day date, amount numeric(18,2),
 row_data jsonb NOT NULL, reason text NOT NULL, PRIMARY KEY(job,seq));
CREATE INDEX category_lookup ON entries(job,category,seq);
CREATE INDEX sales_trend ON entries(job,day) WHERE reason='';
"""
