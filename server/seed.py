import os
from .db import run
from .main import hasher

if os.getenv("APP_ENV") == "local" and os.getenv("SEED_DEMO") == "yes":
    secret = os.environ["DEMO_PASSWORD"]
    if not 12 <= len(secret) <= 128:
        raise ValueError("Choose a 12–128 character DEMO_PASSWORD")
    for role in ("user", "admin"):
        run(
            """INSERT INTO accounts(email,secret,admin) VALUES(:e,:p,:a)
          ON CONFLICT(email) DO NOTHING""",
            e=role + "@example.test",
            p=hasher.hash(secret),
            a=role == "admin",
        )
