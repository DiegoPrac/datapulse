import csv
import io
import random
from datetime import date, timedelta
from pathlib import Path

from .clean import FIELDS


def generate(n=100000, seed=2408):
    rng = random.Random(seed)
    file = io.StringIO(newline="")
    writer = csv.writer(file)
    writer.writerow(FIELDS)
    prev: list = []
    for i in range(1, n + 1):
        if i % 37 == 0:
            writer.writerow(prev)
            continue
        cat, product = rng.choice(
            [
                ("Home", "Lamp"),
                ("Office", "Paper"),
                ("Travel", "Backpack"),
                ("Tech", "Mouse"),
                ("Sports", "Ball"),
            ]
        )
        qty, price = rng.randint(1, 8), rng.randint(2, 160)
        day = date(2025, 1, 1) + timedelta(days=rng.randrange(365))
        prev = [
            f"T{i:06}",
            f"C{rng.randrange(5000)}",
            product,
            cat if i % 3 else " " + cat.upper() + " ",
            rng.choice(["ID", "AU", "US", "MY"]),
            qty,
            price,
            qty * price,
            day.isoformat() if i % 4 else day.strftime("%d/%m/%Y"),
            "Card",
            "Paid",
        ]
        if i % 41 == 0:
            prev[8] = "2025-02-30"
        if i % 53 == 0:
            prev[2] = ""
        if i % 67 == 0:
            prev[5] = -1
        if i % 71 == 0:
            prev[9] = ""
        writer.writerow(prev)
    return file.getvalue().encode()


if __name__ == "__main__":
    Path("transactions.csv").write_bytes(generate())
