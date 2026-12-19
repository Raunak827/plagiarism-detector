"""Google sign-in and per-account quotas for the hosted app only."""
import base64
import hashlib
import os
import secrets
from contextlib import closing
from html import escape
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from itsdangerous import BadSignature, URLSafeTimedSerializer
import psycopg2
from pydantic import BaseModel, Field

SESSION = "__Host-review"
NONCE = "__Host-login"
COOKIE = dict(secure=True, httponly=True, samesite="lax", path="/")
LOGIN = Path(__file__).with_name("login.html").read_text()


class Credential(BaseModel):
    credential: str = Field(min_length=1, max_length=8192)


class Quota:
    def __init__(self, url, limit):
        self.url = url
        self.limit = limit
        self.initialized = False

    def remaining(self, account, *, consume=False):
        try:
            with closing(psycopg2.connect(self.url, connect_timeout=8)) as db:
                with db, db.cursor() as cur:
                    cur.execute("SET LOCAL TIME ZONE 'UTC'")
                    if not self.initialized:
                        cur.execute("""CREATE TABLE IF NOT EXISTS review_usage (
                            account TEXT PRIMARY KEY, day DATE NOT NULL,
                            uploads INTEGER NOT NULL CHECK (uploads > 0)
                        )""")
                    if consume:
                        # PostgreSQL serializes competing reservations on the account row.
                        cur.execute("""
                            INSERT INTO review_usage VALUES (%s, CURRENT_DATE, 1)
                            ON CONFLICT (account) DO UPDATE SET
                                day = CURRENT_DATE,
                                uploads = CASE WHEN review_usage.day = CURRENT_DATE
                                    THEN review_usage.uploads + 1 ELSE 1 END
                            WHERE review_usage.day < CURRENT_DATE OR review_usage.uploads < %s
                            RETURNING uploads
                        """, (account, self.limit))
                    else:
                        cur.execute("SELECT uploads FROM review_usage WHERE account=%s AND day=CURRENT_DATE",
                                    (account,))
                    row = cur.fetchone()
                self.initialized = True
        except psycopg2.Error:
            raise HTTPException(503, "Upload counter unavailable. Please retry later.") from None
        if not row and consume:
            raise HTTPException(429, "Daily upload limit reached. Resets at midnight UTC.")
        return max(0, self.limit - (row[0] if row else 0))


def install(site):
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    url = os.getenv("QUOTA_DATABASE_URL", "").strip()
    limit = int(os.getenv("DAILY_UPLOAD_LIMIT", "5"))
    google = bool(client_id and url)
    password = os.getenv("REVIEW_PASSWORD", "")
    if limit < 1 or (not google and len(password) < 16):
        raise RuntimeError("Set a positive upload limit and configure hosted authentication")
    basic = b"Basic " + base64.b64encode(("review:" + password).encode())
    # A restart invalidates sessions, never database counters.
    signer = URLSafeTimedSerializer(secrets.token_bytes(32), salt="review-session")
    quota = Quota(url, limit)

    @site.middleware("http")
    async def authenticate(request: Request, call_next):
        path = request.url.path
        if path == "/healthz" and request.method in ("HEAD", "GET"):
            return PlainTextResponse("ready")
        if request.method == "POST":
            if request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
                return PlainTextResponse("Cross-origin request blocked", 403)
            if google and request.headers.get("x-review") != "1":
                return PlainTextResponse("Missing request header", 403)
        if not google:
            if not secrets.compare_digest(request.headers.get("authorization", "").encode(), basic):
                return PlainTextResponse("Sign in required", 401,
                                         headers={"WWW-Authenticate": 'Basic realm="Document review"'})
            response = await call_next(request)
        else:
            try:
                account = signer.loads(request.cookies.get(SESSION, ""), max_age=86400)
            except BadSignature:
                account = None
            if not account and path == "/" and request.method == "GET":
                nonce = secrets.token_urlsafe(32)
                response = HTMLResponse(LOGIN.replace("{{client}}", escape(client_id))
                                        .replace("{{nonce}}", nonce).replace("{{limit}}", str(limit)))
                response.set_cookie(NONCE, nonce, max_age=600, **COOKIE)
            elif path == "/auth/google" and request.method == "POST":
                length = request.headers.get("content-length", "")
                if not length.isdigit() or len(length) > 5 or int(length) > 12000:
                    return PlainTextResponse("Invalid request", 400)
                response = await call_next(request)
            elif not account:
                return JSONResponse({"detail": "Sign in again to continue."}, 401)
            else:
                request.state.account = account
                request.state.quota = quota
                response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @site.get("/auth/account")
    def current(request: Request):
        if not google:
            return {"google": False}
        return {"google": True, "remaining": quota.remaining(request.state.account), "limit": limit}

    if not google:
        return

    @site.post("/auth/google")
    def login(request: Request, body: Credential):
        nonce = request.cookies.get(NONCE)
        if not nonce:
            raise HTTPException(401, "Reload the page and sign in again.")
        try:
            claims = id_token.verify_oauth2_token(body.credential, GoogleRequest(), client_id)
        except (ValueError, GoogleAuthError):
            raise HTTPException(401, "Google sign-in failed. Reload and retry.") from None
        if not claims.get("sub") or claims.get("nonce") != nonce:
            raise HTTPException(401, "Invalid sign-in. Reload and retry.")
        account = hashlib.sha256(("review:" + claims["sub"]).encode()).hexdigest()
        response = JSONResponse({"ok": True})
        response.delete_cookie(NONCE, **COOKIE)
        response.set_cookie(SESSION, signer.dumps(account), max_age=86400, **COOKIE)
        return response

    @site.post("/auth/logout")
    def logout():
        response = JSONResponse({"ok": True})
        response.delete_cookie(SESSION, **COOKIE)
        return response
