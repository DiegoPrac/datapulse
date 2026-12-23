import csv
import io
import json
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from server.clean import classify, decode, safe
from server.generate import generate
from server.main import app
from server.worker import once


def account():
    client = TestClient(app, headers={"X-Pulse": "1"})
    credentials = {"email": str(uuid4()) + "@example.test", "password": str(uuid4())}
    assert client.post("/api/auth/register", json=credentials).status_code == 200
    return client, credentials


def test_cleanup():
    seen = set()
    rows = list(decode(generate(100), "csv"))
    assert classify(rows[2], seen)[0]["category"].istitle()
    assert classify(rows[2], seen)[1] == "duplicate"
    assert classify(rows[40], seen)[1] == "date"
    assert classify(rows[52], seen)[1] == "missing product"
    assert classify(rows[66], seen)[1] == "amount"
    assert classify(rows[70], seen)[0]["payment_method"] == "Unknown"
    assert generate(100) == generate(100)


def test_auth():
    c, creds = account()
    assert c.get("/api/admin").status_code == 403
    assert c.post("/api/logout").status_code == 200
    assert c.get("/api/datasets").status_code == 401
    assert c.post("/api/auth/login", json=creds).status_code == 200
    assert (
        c.post(
            "/api/auth/login",
            json=dict(email="admin@example.test", password=os.environ["DEMO_PASSWORD"]),
        ).status_code
        == 200
    )
    assert c.get("/api/admin").status_code == 200


@pytest.mark.parametrize("fmt", ["csv", "json"])
def test_pipeline(fmt):
    c, _ = account()
    other, _ = account()
    rows = list(decode(generate(100), "csv"))
    rows[0]["product"] = " =1+2"
    if fmt == "json":
        body = json.dumps(rows).encode()
    else:
        f = io.StringIO()
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
        body = f.getvalue().encode()
    r = c.post("/api/datasets", files={"file": ("demo." + fmt, body)})
    assert r.status_code == 202
    url = "/api/datasets/" + str(r.json()["id"])
    assert other.get(url + "/rows").status_code == 404
    assert other.delete(url).status_code == 404
    assert other.post(url + "/retry").status_code == 404
    assert once()
    j = c.get(url + "/report").json()[0]
    assert j["state"] == "done" and j["processed"] == 100 and j["duplicates"] == 2
    assert c.get(url + "/rows?status=clean").json()["stats"]["n"] == j["accepted"]
    assert len(c.get(url + "/rows?export=json&status=duplicate").json()) == 2
    assert "'=1+2" in c.get(url + "/rows?export=csv").text
    assert c.patch(url, json={"name": "New name"}).is_success
    assert c.delete(url).is_success


def test_bad_file_retry():
    c, _ = account()
    assert (
        c.post("/api/datasets", files={"file": ("bad.exe", b"data")}).status_code == 415
    )
    d = c.post("/api/datasets", files={"file": ("bad.json", b"{}")}).json()
    url = f"/api/datasets/{d['id']}"
    assert once()
    assert c.get(url + "/report").json()[0]["state"] == "failed"
    assert c.post(url + "/retry").status_code == 202
    assert once()
    assert len(c.get(url + "/report").json()) == 2
    assert safe("  @SUM(1)").startswith("'")
