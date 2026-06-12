import logging
import os
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

logger = logging.getLogger("uvicorn.error")

BASE_DIR = Path(__file__).resolve().parent
IS_VERCEL = bool(os.environ.get("VERCEL"))

DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
STORAGE_READY = True
STORAGE_BACKEND = "sqlite"

SUPABASE_POOLER_MESSAGE = (
    "Supabase direct connection (db.*.supabase.co:5432) does not work on Vercel. "
    "In Supabase → Project Settings → Database → Connection string, "
    "set Mode to Transaction, copy the URI (port 6543, host *.pooler.supabase.com), "
    "and update DATABASE_URL in Vercel, then redeploy."
)


def is_supabase_direct_url(url: str) -> bool:
    return "db." in url and ".supabase.co" in url and ":5432" in url


if not DATABASE_URL:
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
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    if DATABASE_URL.startswith("postgresql"):
        STORAGE_BACKEND = "postgresql"
    if IS_VERCEL and is_supabase_direct_url(DATABASE_URL):
        STORAGE_READY = False
        logger.error(SUPABASE_POOLER_MESSAGE)

connect_args = (
    {"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {"sslmode": "require"}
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

Base = declarative_base()

STORAGE_SETUP_MESSAGE = (
    "Database not configured on Vercel. "
    "Create a free Postgres database (Neon or Supabase), "
    "copy the connection string, and add it as DATABASE_URL "
    "in Vercel → Project → Settings → Environment Variables, "
    "then redeploy."
)


def storage_setup_message() -> str:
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


def migrate_schema():
    if not STORAGE_READY:
        return

    inspector = inspect(engine)
    table_names = inspector.get_table_names()
    is_postgres = STORAGE_BACKEND == "postgresql"

    if "clicks" in table_names:
        columns = {column["name"] for column in inspector.get_columns("clicks")}
        with engine.begin() as conn:
            if "country_code" not in columns:
                conn.execute(text("ALTER TABLE clicks ADD COLUMN country_code VARCHAR"))
            if "region" not in columns:
                conn.execute(text("ALTER TABLE clicks ADD COLUMN region VARCHAR"))

    if "urls" in table_names:
        columns = {column["name"] for column in inspector.get_columns("urls")}
        with engine.begin() as conn:
            if "updated_at" not in columns:
                column_type = "TIMESTAMP WITH TIME ZONE" if is_postgres else "DATETIME"
                conn.execute(text(f"ALTER TABLE urls ADD COLUMN updated_at {column_type}"))
                conn.execute(text("UPDATE urls SET updated_at = created_at"))
            if "expires_at" not in columns:
                column_type = "TIMESTAMP WITH TIME ZONE" if is_postgres else "DATETIME"
                conn.execute(text(f"ALTER TABLE urls ADD COLUMN expires_at {column_type}"))
            if "is_active" not in columns:
                default = "TRUE" if is_postgres else "1"
                conn.execute(
                    text(f"ALTER TABLE urls ADD COLUMN is_active BOOLEAN DEFAULT {default}")
                )
                conn.execute(text("UPDATE urls SET is_active = TRUE WHERE is_active IS NULL"))
            if "user_id" not in columns:
                conn.execute(text("ALTER TABLE urls ADD COLUMN user_id INTEGER"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_urls_user_id ON urls (user_id)"))

    if "qr_codes" in table_names:
        columns = {column["name"] for column in inspector.get_columns("qr_codes")}
        with engine.begin() as conn:
            if "user_id" not in columns:
                conn.execute(text("ALTER TABLE qr_codes ADD COLUMN user_id INTEGER"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_qr_codes_user_id ON qr_codes (user_id)"))

    if "users" in table_names:
        columns = {column["name"] for column in inspector.get_columns("users")}
        with engine.begin() as conn:
            if "google_id" not in columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN google_id VARCHAR"))
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_google_id ON users (google_id)"))
            if "auth_provider" not in columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN auth_provider VARCHAR DEFAULT 'local'"))
                conn.execute(text("UPDATE users SET auth_provider = 'local' WHERE auth_provider IS NULL"))
            if "full_name" not in columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN full_name VARCHAR"))
            if "role" not in columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR DEFAULT 'staff'"))
                conn.execute(text("UPDATE users SET role = 'staff' WHERE role IS NULL"))

    if "plans" not in table_names:
        Base.metadata.tables["plans"].create(bind=engine, checkfirst=True)

    if "subscriptions" not in table_names:
        Base.metadata.tables["subscriptions"].create(bind=engine, checkfirst=True)

    if "plans" in table_names:
        columns = {column["name"] for column in inspector.get_columns("plans")}
        with engine.begin() as conn:
            if "stripe_price_id" not in columns:
                conn.execute(text("ALTER TABLE plans ADD COLUMN stripe_price_id VARCHAR"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_plans_stripe_price_id ON plans (stripe_price_id)"))

    if "subscriptions" in table_names:
        columns = {column["name"] for column in inspector.get_columns("subscriptions")}
        with engine.begin() as conn:
            if "stripe_subscription_id" not in columns:
                conn.execute(text("ALTER TABLE subscriptions ADD COLUMN stripe_subscription_id VARCHAR"))
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_subscriptions_stripe_subscription_id ON subscriptions (stripe_subscription_id)"))

    if "users" in table_names:
        columns = {column["name"] for column in inspector.get_columns("users")}
        with engine.begin() as conn:
            if "stripe_customer_id" not in columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN stripe_customer_id VARCHAR"))
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_stripe_customer_id ON users (stripe_customer_id)"))


def get_db():
    ensure_storage_ready()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
