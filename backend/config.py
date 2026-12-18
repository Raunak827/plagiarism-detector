import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT.parent / ".env")
load_dotenv(ROOT / ".env")


def db_params():
    if url := os.getenv("DATABASE_URL"):
        return dict(dsn=url, connect_timeout=8)
    if not os.getenv("POSTGRES_PASSWORD"):
        raise RuntimeError("Set POSTGRES_PASSWORD or DATABASE_URL")
    return dict(
        dbname=os.getenv("POSTGRES_DB", "plagiarism_db"),
        user=os.getenv("POSTGRES_USER", "detector_admin"),
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        connect_timeout=8,
    )


MAX_BYTES = int(os.getenv("MAX_PDF_MB", "10")) * 1024 * 1024
if MAX_BYTES <= 0:
    raise ValueError("MAX_PDF_MB must be positive")
ORIGINS = [s.strip() for s in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if s.strip()]
if "*" in ORIGINS:
    raise ValueError("Specify individual allowed origins")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
