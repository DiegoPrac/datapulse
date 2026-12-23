import csv
import hashlib
import io
import json
import os
import secrets
import time
from pathlib import Path
from typing import Literal

import pandas as pd
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .clean import FIELDS, safe
from .db import engine, query, run
from .generate import generate

app = FastAPI(title="DataPulse", version="1.0")
origin = os.getenv("APP_ORIGIN", "http://localhost:8000")
hasher = PasswordHasher()
attempts: dict[str, list[float]] = {}
MAX = 20 * 1024 * 1024


@app.middleware("http")
async def guards(req: Request, call_next):
    if req.method not in ("GET", "HEAD"):
        if (
            req.headers.get("origin", origin) != origin
            or req.headers.get("x-pulse") != "1"
        ):
            return Response(
                '{"detail":"Request rejected"}', 403, media_type="application/json"
            )
        size = req.headers.get("content-length", "0" if req.method == "DELETE" else "")
        if not size.isdecimal() or int(size) > MAX + 4096:
            return Response(
                '{"detail":"Upload exceeds limit"}', 413, media_type="application/json"
            )
    response = await call_next(req)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    return response


def token(req: Request) -> str:
    return hashlib.sha256(req.cookies.get("pulse", "").encode()).hexdigest()


def current(req: Request) -> dict:
    rows = query(
        """SELECT a.id,a.email,a.admin FROM sessions s JOIN accounts a ON a.id=s.owner
                    WHERE s.token=:token AND expires>now()""",
        token=token(req),
    )
    if not rows:
        raise HTTPException(401, "Please sign in")
    return rows[0]


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    password: str = Field(min_length=12, max_length=128)


class Rename(BaseModel):
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")


@app.post("/api/auth/{mode}")
def auth(
    mode: Literal["login", "register"], body: Credentials, req: Request, res: Response
):
    email = body.email.lower()
    now = time.monotonic()
    for k in list(attempts):
        if attempts.get(k, [now])[-1] < now - 60:
            attempts.pop(k, None)
    history = [t for t in attempts.get(email, []) if t > now - 60]
    if len(history) >= 8 or len(attempts) >= 5000:
        raise HTTPException(429, "Try again in a minute")
    attempts[email] = history + [now]
    if mode == "register":
        try:
            run(
                "INSERT INTO accounts(email,secret) VALUES (:e,:p)",
                e=email,
                p=hasher.hash(body.password),
            )
        except IntegrityError:
            raise HTTPException(409, "Account unavailable")
    rows = query("SELECT id,secret FROM accounts WHERE email=:e", e=email)
    try:
        if not rows or not hasher.verify(rows[0]["secret"], body.password):
            raise HTTPException(401, "Invalid login")
    except VerificationError:
        raise HTTPException(401, "Invalid login")
    key = secrets.token_urlsafe(32)
    run("DELETE FROM sessions WHERE expires<=now() OR token=:t", t=token(req))
    run(
        "INSERT INTO sessions VALUES (:t,:u,now()+interval '12 hours')",
        t=hashlib.sha256(key.encode()).hexdigest(),
        u=rows[0]["id"],
    )
    res.set_cookie(
        "pulse",
        key,
        max_age=43200,
        httponly=True,
        secure=origin.startswith("https://"),
        samesite="lax",
    )
    return {"email": email}


@app.post("/api/logout")
def logout(req: Request, res: Response):
    run("DELETE FROM sessions WHERE token=:t", t=token(req))
    res.delete_cookie("pulse")
    return {"ok": True}


@app.get("/api/admin")
def admin(user=Depends(current)):
    if not user["admin"]:
        raise HTTPException(403, "Administrator required")
    return query("SELECT state,count(*) AS jobs FROM jobs GROUP BY state")


def own(did: int, user: dict):
    if not query(
        "SELECT id FROM datasets WHERE id=:i AND owner=:u", i=did, u=user["id"]
    ):
        raise HTTPException(404, "Dataset unavailable")


def create(owner: int, name: str, fmt: str, data: bytes):
    with engine.begin() as conn:
        did = conn.execute(
            text("""INSERT INTO datasets(owner,name,format,original)
            VALUES(:u,:n,:f,:b) RETURNING id"""),
            dict(u=owner, n=name, f=fmt, b=data),
        ).scalar_one()
        conn.execute(text("INSERT INTO jobs(dataset) VALUES(:i)"), dict(i=did))
    return {"id": did}


@app.post("/api/datasets", status_code=202)
def upload(file: UploadFile, user=Depends(current)):
    name = (file.filename or "").replace("\\", "/").split("/")[-1][:100]
    fmt = name.split(".")[-1].lower()
    if fmt not in ("csv", "json"):
        raise HTTPException(415, "Expected CSV or JSON")
    data = file.file.read(MAX + 1)
    if not data or len(data) > MAX:
        raise HTTPException(413, "Choose a nonempty file up to 20 MiB")
    return create(user["id"], name, fmt, data)


@app.post("/api/sample", status_code=202)
def sample(user=Depends(current)):
    return create(user["id"], "Retail transactions · 2025", "csv", generate(5000))


@app.get("/api/datasets")
def dashboard(user=Depends(current)):
    items = query(
        """SELECT d.id,d.name,d.format,d.created,octet_length(d.original) AS bytes,
    j.id AS job,j.state,j.processed,j.invalid,j.duplicates,j.missing,j.log,
    extract(epoch from j.finished-j.started) AS seconds
    FROM datasets d JOIN LATERAL (SELECT * FROM jobs WHERE dataset=d.id ORDER BY id DESC LIMIT 1) j ON true
    WHERE d.owner=:u ORDER BY d.created DESC""",
        u=user["id"],
    )
    return {"user": user, "items": items}


@app.patch("/api/datasets/{did}")
def rename(did: int, data: Rename, user=Depends(current)):
    own(did, user)
    run(
        "UPDATE datasets SET name=:n WHERE id=:i AND owner=:u",
        n=data.name.strip(),
        i=did,
        u=user["id"],
    )
    return {"ok": True}


@app.delete("/api/datasets/{did}")
def remove(did: int, user=Depends(current)):
    own(did, user)
    run("DELETE FROM datasets WHERE id=:i AND owner=:u", i=did, u=user["id"])
    return {"ok": True}


@app.post("/api/datasets/{did}/retry", status_code=202)
def retry(did: int, user=Depends(current)):
    own(did, user)
    with engine.begin() as c:
        c.execute(text("SELECT id FROM datasets WHERE id=:i FOR UPDATE"), dict(i=did))
        if c.execute(
            text(
                "SELECT id FROM jobs WHERE dataset=:i AND state IN ('running','queued')"
            ),
            dict(i=did),
        ).first():
            raise HTTPException(409, "Still processing")
        c.execute(text("INSERT INTO jobs(dataset) VALUES(:i)"), dict(i=did))
    return {"ok": True}


def report(did: int):
    return query(
        """SELECT *,processed-invalid-duplicates AS accepted,
      round(100.0*(processed-invalid-duplicates)/nullif(processed,0),2) AS quality,
      round(100.0*(1-missing/(11.0*nullif(processed,0))),2) AS completeness
      FROM jobs WHERE dataset=:i ORDER BY id DESC""",
        i=did,
    )


@app.get("/api/datasets/{did}/report")
def history(did: int, user=Depends(current)):
    own(did, user)
    return report(did)


def filters(job: int, q: str, category: str, status: str):
    where = """job=:j AND (:q='' OR strpos(lower(tx||' '||(row_data->>'product')),lower(:q))>0)
               AND (:cat='' OR category=:cat)"""
    where += {
        "all": "",
        "clean": " AND reason=''",
        "invalid": " AND reason NOT IN ('','duplicate')",
        "duplicate": " AND reason='duplicate'",
    }[status]
    return where, dict(j=job, q=q, cat=category)


@app.get("/api/datasets/{did}/rows")
def rows(
    did: int,
    q: str = Query("", max_length=80),
    category: str = Query("", max_length=250),
    status: Literal["all", "clean", "invalid", "duplicate"] = "all",
    sort: Literal["source", "amount", "recent"] = "source",
    page: int = Query(1, ge=1, le=10000),
    export: Literal["csv", "json", "preview"] = "preview",
    user=Depends(current),
):
    own(did, user)
    latest = report(did)[0]
    if latest["state"] != "done":
        raise HTTPException(409, "Dataset not ready")
    where, args = filters(latest["id"], q, category, status)
    order = {
        "source": "seq",
        "amount": "amount DESC NULLS LAST,seq",
        "recent": "day DESC NULLS LAST,seq",
    }[sort]
    sql = (
        "SELECT seq,row_data,reason FROM entries WHERE " + where + " ORDER BY " + order
    )
    if export != "preview":

        def stream():
            buf = io.StringIO()
            writer = csv.writer(buf, quoting=csv.QUOTE_ALL)
            if export == "csv":
                writer.writerow(FIELDS + ["reason"])
                yield buf.getvalue()
            else:
                yield "["
            with engine.connect().execution_options(stream_results=True) as c:
                for n, (_, item, reason) in enumerate(c.execute(text(sql), args)):
                    if export == "csv":
                        buf.seek(0)
                        buf.truncate()
                        writer.writerow(
                            [safe(item[k]) for k in FIELDS] + [safe(reason)]
                        )
                        yield buf.getvalue()
                    else:
                        yield ("," if n else "") + json.dumps(dict(item, reason=reason))
            if export == "json":
                yield "]"

        return StreamingResponse(
            stream(),
            media_type="text/csv" if export == "csv" else "application/json",
            headers={
                "Content-Disposition": "attachment; filename=transactions." + export
            },
        )
    records = query(sql + " LIMIT 20 OFFSET :offset", offset=(page - 1) * 20, **args)
    cats = query(
        """SELECT category,count(*) AS n,coalesce(sum(amount),0)::float AS value
                    FROM entries WHERE """
        + where
        + " GROUP BY category ORDER BY n DESC,category LIMIT 15",
        **args,
    )
    trend = query(
        """SELECT to_char(day,'YYYY-MM') AS month,sum(amount)::float AS value FROM entries WHERE """
        + where
        + " AND reason='' GROUP BY 1 ORDER BY 1 LIMIT 120",
        **args,
    )
    stats = query(
        "SELECT count(*) AS n,avg(amount)::float AS mean,sum(amount)::float AS total FROM entries WHERE "
        + where,
        **args,
    )[0]
    if trend:
        frame = pd.DataFrame(trend)
        frame["change"] = frame.value.diff().fillna(0)
        trend = frame.to_dict(orient="records")
    return dict(rows=records, stats=stats, categories=cats, trend=trend)


if Path("dist").is_dir():
    app.mount("/", StaticFiles(directory="dist", html=True), name="ui")
