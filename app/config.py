import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
IS_VERCEL = bool(os.environ.get("VERCEL"))
UPLOAD_DIR = Path("/tmp/uploads") if IS_VERCEL else BASE_DIR / "uploads"

RESERVED_PATHS = {
    "api",
    "stats",
    "all",
    "shorten",
    "dashboard",
    "docs",
    "redoc",
    "openapi.json",
    "health",
    "qr",
}
