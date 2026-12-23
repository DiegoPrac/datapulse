import os

from sqlalchemy import create_engine, text

engine = create_engine(
    os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+psycopg://", 1),
    pool_pre_ping=True,
)


def query(sql: str, **args):
    with engine.begin() as c:
        return [dict(row) for row in c.execute(text(sql), args).mappings()]


def run(sql: str, **args):
    with engine.begin() as c:
        c.execute(text(sql), args)
