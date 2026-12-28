"""Engine, sessions and storage status."""

import logging

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import BASE_DIR, IS_VERCEL
from app.db.url import (
    IS_RAILWAY,
    RAILWAY_INTERNAL_PROXY_MESSAGE,
    RAILWAY_PUBLIC_PROXY_MESSAGE,
    STORAGE_SETUP_MESSAGE,
    SUPABASE_POOLER_MESSAGE,
    database_host,
    is_railway_public_proxy_url,
    is_supabase_direct_url,
    normalize_postgres_url,
    postgres_connect_args,
    resolve_database_url,
)

logger = logging.getLogger("uvicorn.error")

_raw_database_url = resolve_database_url()
STORAGE_READY = True
STORAGE_BACKEND = "sqlite"

if not _raw_database_url:
    if IS_VERCEL:
        STORAGE_READY = False
        STORAGE_BACKEND = "none"
        DATABASE_URL = "sqlite:///:memory:"
        logger.error(
            "DATABASE_URL is not set on Vercel. "
            "Short links cannot persist without a database. "
            "Add a free Neon/Supabase Postgres URL to Vercel env vars."
        )
    else:
        DATABASE_URL = f"sqlite:///{BASE_DIR / 'database.db'}"
else:
    DATABASE_URL = normalize_postgres_url(_raw_database_url)
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    if DATABASE_URL.startswith("postgresql"):
        STORAGE_BACKEND = "postgresql"
        logger.info("Postgres host: %s", database_host(DATABASE_URL))
        if IS_RAILWAY and is_railway_public_proxy_url(DATABASE_URL):
            logger.error(RAILWAY_PUBLIC_PROXY_MESSAGE)
    if IS_VERCEL and is_supabase_direct_url(DATABASE_URL):
        STORAGE_READY = False
        logger.error(SUPABASE_POOLER_MESSAGE)

connect_args = (
    {"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else postgres_connect_args(DATABASE_URL)
)

engine_kwargs = {"connect_args": connect_args}
if STORAGE_BACKEND == "postgresql":
    engine_kwargs["poolclass"] = NullPool

engine = create_engine(DATABASE_URL, **engine_kwargs)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def storage_setup_message() -> str:
    if DATABASE_URL and ".railway.internal" in DATABASE_URL:
        return RAILWAY_INTERNAL_PROXY_MESSAGE
    if DATABASE_URL and is_railway_public_proxy_url(DATABASE_URL):
        return RAILWAY_PUBLIC_PROXY_MESSAGE
    if DATABASE_URL and is_supabase_direct_url(DATABASE_URL):
        return SUPABASE_POOLER_MESSAGE
    return STORAGE_SETUP_MESSAGE


def storage_info() -> dict:
    return {
        "ready": STORAGE_READY,
        "backend": STORAGE_BACKEND,
        "persistent": STORAGE_BACKEND in {"sqlite", "postgresql"} and STORAGE_READY,
        "environment": "vercel" if IS_VERCEL else "local",
        "message": None if STORAGE_READY else storage_setup_message(),
    }


def ensure_storage_ready() -> None:
    if not STORAGE_READY:
        raise HTTPException(status_code=503, detail=storage_setup_message())


def get_db():
    ensure_storage_ready()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
