"""Run the built UI and API on loopback with an isolated PostgreSQL data directory."""
import os
from pathlib import Path
import sys

import pgserver

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"


def run():
    if sys.platform == "win32":
        raise SystemExit("Use Compose on Windows. This launcher requires Unix sockets.")
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    if (LOCAL / "minilm").is_dir():
        os.environ["MINILM_PATH"] = str(LOCAL / "minilm")
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    server = pgserver.get_server(LOCAL / "postgres")
    try:
        os.environ["DATABASE_URL"] = server.get_uri()
        if sys.argv[1:] == ["--test"]:
            import pytest
            os.environ["TEST_DATABASE_URL"] = server.get_uri()
            return pytest.main([str(ROOT / "backend/tests"), "-q"])
        from build_index import build
        if len(sys.argv) > 1:
            build([Path(p) for p in sys.argv[1:]])
            return
        import uvicorn
        from fastapi import FastAPI
        from fastapi.staticfiles import StaticFiles
        from starlette.middleware.trustedhost import TrustedHostMiddleware
        from main import app, lifespan
        import psycopg2
        from contextlib import closing
        with closing(psycopg2.connect(server.get_uri())) as conn, conn.cursor() as cur:
            cur.execute("SELECT to_regclass('corpus_snapshot')")
            if cur.fetchone()[0] is None:
                build([ROOT / "backend/sample_paper.pdf"])
        site = FastAPI(lifespan=lambda _: lifespan(app), docs_url=None, redoc_url=None)
        site.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
        site.mount("/api", app)
        site.mount("/", StaticFiles(directory=ROOT / "frontend/dist", html=True))
        uvicorn.run(site, host="127.0.0.1", port=5173)
    finally:
        server.cleanup()


if __name__ == "__main__":
    sys.exit(run())
