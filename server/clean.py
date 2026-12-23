"""Transactions are normalized into new records. Originals remain immutable."""

import csv
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Iterator

FIELDS = "transaction_id customer_id product category country quantity unit_price total_amount transaction_date payment_method order_status".split()
REQUIRED = set(FIELDS) - {"payment_method", "order_status"}
LIMIT = 150000


def decode(data: bytes, fmt: str) -> Iterator[dict]:
    source = io.StringIO(data.decode("utf-8-sig"), newline="")
    rows: Iterator[dict]
    if fmt == "csv":
        reader = csv.DictReader(source, strict=True)
        if (
            not reader.fieldnames
            or len(reader.fieldnames) != len(FIELDS)
            or set(reader.fieldnames) != set(FIELDS)
        ):
            raise ValueError("Unexpected CSV columns")
        rows = iter(reader)
    elif fmt == "json":
        obj = json.load(source)
        if not isinstance(obj, list):
            raise ValueError("Provide an array of transactions")
        rows = iter(obj)
    else:
        raise ValueError("Unknown format")
    count = 0
    for count, row in enumerate(rows, 1):
        if count > LIMIT or not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError("Invalid row count or keys")
        if any(
            isinstance(v, (dict, list, bool)) or len(str(v)) > 250 or "\x00" in str(v)
            for v in row.values()
        ):
            raise ValueError("Invalid cell")
        yield row
    if not count:
        raise ValueError("Empty file")


def normalize(row: dict) -> tuple[dict, list[str], int]:
    item = {
        k: " ".join(str(v).split()) if v is not None else "" for k, v in row.items()
    }
    missing = sum(not v for v in item.values())
    errors = ["missing " + k for k in FIELDS if k in REQUIRED and not item[k]]
    for key in ("payment_method", "order_status"):
        item[key] = item[key] or "Unknown"
    item["category"] = item["category"].casefold().title()
    item["country"] = item["country"].upper()
    if not re.fullmatch("[A-Z]{2}", item["country"]):
        errors.append("country")
    for key in ("transaction_id", "customer_id"):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", item[key]):
            errors.append(key)
    try:
        value = item["transaction_date"]
        item["transaction_date"] = (
            datetime.strptime(value, "%d/%m/%Y").date()
            if "/" in value
            else date.fromisoformat(value)
        ).isoformat()
    except ValueError:
        errors.append("date")
    try:
        if not all(
            re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", item[k])
            for k in ("unit_price", "total_amount")
        ):
            raise ValueError
        qty = int(item["quantity"])
        price, amount = Decimal(item["unit_price"]), Decimal(item["total_amount"])
        if not 0 < qty <= 100000 or price < 0 or price * qty != amount:
            raise ValueError
        item.update(
            quantity=str(qty), unit_price=f"{price:.2f}", total_amount=f"{amount:.2f}"
        )
    except (ValueError, InvalidOperation):
        errors.append("amount")
    return item, errors, missing


def classify(row: dict, seen: set[str]) -> tuple[dict, str, int]:
    item, errors, missing = normalize(row)
    tx = item["transaction_id"]
    if errors:
        return item, ", ".join(errors), missing
    if tx in seen:
        return item, "duplicate", missing
    seen.add(tx)
    return item, "", missing


def safe(value: object) -> str:
    s = str(value)
    return (
        "'" + s
        if s.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
        or s.startswith(("\r", "\n", "\t"))
        else s
    )
