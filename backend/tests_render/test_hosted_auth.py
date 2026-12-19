from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from uuid import uuid4

import psycopg2
import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

import hosted_auth as auth


def site_client(monkeypatch, google=True):
    monkeypatch.setenv("REVIEW_PASSWORD", "test-only-password")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "demo.apps.googleusercontent.com" if google else "")
    monkeypatch.setenv("QUOTA_DATABASE_URL", "postgresql:///unused")
    site = FastAPI()
    auth.install(site)

    @site.get("/")
    def home():
        return {"signed_in": True}

    api = FastAPI()

    @api.post("/analyze")
    def charge(request: Request):
        return request.state.quota.remaining(request.state.account, consume=True)

    site.mount("/api", api)
    return TestClient(site, base_url="https://testserver", headers={"X-Review": "1"})


def test_legacy(monkeypatch):
    c = site_client(monkeypatch, False)
    assert c.get("/").status_code == 401
    assert c.get("/", auth=("review", "test-only-password")).status_code == 200


def test_signin(monkeypatch):
    c = site_client(monkeypatch)
    assert c.get("/healthz").status_code == 200
    assert "accounts.google.com" in c.get("/").text
    assert c.post("/api/analyze", auth=("review", "test-only-password")).status_code == 401
    claims = {"sub": "test-user", "nonce": "wrong"}

    def verify(token, request, audience):
        assert audience == "demo.apps.googleusercontent.com"
        if token == "invalid":
            raise ValueError
        return claims

    monkeypatch.setattr(auth.id_token, "verify_oauth2_token", verify)
    assert c.post("/auth/google", json={"credential": "invalid"}).status_code == 401
    assert c.post("/auth/google", json={"credential": "token"}).status_code == 401
    claims["nonce"] = c.cookies[auth.NONCE]
    res = c.post("/auth/google", json={"credential": "token"})
    assert res.status_code == 200
    assert "HttpOnly" in res.headers["set-cookie"] and "Secure" in res.headers["set-cookie"]
    assert c.post("/auth/google", json={"credential": "token"}).status_code == 401
    assert c.get("/").json()["signed_in"]
    assert c.post("/api/analyze", headers={"sec-fetch-site": "cross-site"}).status_code == 403
    monkeypatch.setattr(auth.Quota, "remaining", lambda self, key, consume: 4 if consume else 5)
    assert c.post("/api/analyze").json() == 4
    c.headers.pop("X-Review")
    assert c.post("/api/analyze").status_code == 403
    c.headers["X-Review"] = "1"
    assert c.post("/auth/logout").status_code == 200
    assert c.post("/api/analyze").status_code == 401


def test_db_failure(monkeypatch):
    def fail(*args, **kwargs):
        raise psycopg2.OperationalError("secret")
    monkeypatch.setattr(auth.psycopg2, "connect", fail)
    with pytest.raises(HTTPException) as error:
        auth.Quota("unused", 5).remaining("example", consume=True)
    assert error.value.status_code == 503 and "secret" not in error.value.detail


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="requires test PostgreSQL")
def test_quota():
    url = os.environ["TEST_DATABASE_URL"]
    quota = auth.Quota(url, 5)
    key = uuid4().hex
    assert quota.remaining(key) == 5

    def reserve(_):
        try:
            return quota.remaining(key, consume=True)
        except HTTPException as exc:
            assert exc.status_code == 429
            return -1

    with ThreadPoolExecutor(8) as pool:
        assert sorted(pool.map(reserve, range(10))) == [-1] * 5 + list(range(5))
    assert auth.Quota(url, 5).remaining(key) == 0
    assert quota.remaining(key + "other") == 5
    with closing(psycopg2.connect(url)) as db, db, db.cursor() as cur:
        cur.execute("UPDATE review_usage SET day=CURRENT_DATE-1 WHERE account=%s", (key,))
    assert quota.remaining(key, consume=True) == 4
    with closing(psycopg2.connect(url)) as db, db, db.cursor() as cur:
        cur.execute("DELETE FROM review_usage WHERE account=%s", (key,))
