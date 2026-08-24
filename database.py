import logging
import os
import socket
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

logger = logging.getLogger("uvicorn.error")

BASE_DIR = Path(__file__).resolve().parent
IS_VERCEL = bool(os.environ.get("VERCEL"))
IS_RAILWAY = bool(os.environ.get("RAILWAY_ENVIRONMENT"))

RAILWAY_PUBLIC_PROXY_MESSAGE = (
    "This API is using Railway's public Postgres proxy (*.proxy.rlwy.net), which is "
    "not responding with Postgres wire protocol. On the API service, add "
    "DATABASE_PRIVATE_URL=${{Postgres.DATABASE_PRIVATE_URL}} (or re-link Postgres "
    "in the Railway dashboard) and redeploy."
)


def is_railway_postgres_url(url: str) -> bool:
    return ".railway.internal" in url or ".proxy.rlwy.net" in url


def is_railway_public_proxy_url(url: str) -> bool:
    return ".proxy.rlwy.net" in url


def normalize_postgres_url(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.scheme.startswith("postgres"):
        return url
    query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if key.lower()
        not in ("sslmode", "sslnegotiation", "sslcert", "sslkey", "sslrootcert")
    ]
    return urlunparse(parsed._replace(query=urlencode(query)))


def build_url_from_pg_env() -> str | None:
    host = os.environ.get("PGHOST")
    if not host:
        return None
    user = os.environ.get("PGUSER", "postgres")
    password = os.environ.get("PGPASSWORD", "")
    database = os.environ.get("PGDATABASE", "railway")
    port = os.environ.get("PGPORT", "5432")
    return f"postgresql://{user}:{password}@{host}:{port}/{database}"


def database_host(url: str) -> str:
    try:
        return urlparse(url).hostname or "unknown"
    except Exception:
        return "unknown"


def resolve_database_url() -> str | None:
    private = os.environ.get("DATABASE_PRIVATE_URL")
    if private:
        return private

    pg_url = build_url_from_pg_env()
    if pg_url and IS_RAILWAY and ".railway.internal" in pg_url:
        return pg_url

    for key in ("DATABASE_URL", "POSTGRES_URL"):
        value = os.environ.get(key)
        if not value:
            continue
        if (
            IS_RAILWAY
            and is_railway_public_proxy_url(value)
            and pg_url
            and ".railway.internal" in pg_url
        ):
            logger.warning(
                "Ignoring public Postgres proxy in %s; using PGHOST (%s) instead.",
                key,
                database_host(pg_url),
            )
            return pg_url
        return value

    return pg_url


RAILWAY_INTERNAL_PROXY_MESSAGE = (
    "Postgres at postgres.railway.internal returned HTTP instead of the Postgres "
    "protocol. This usually means the Postgres service is misconfigured or was "
    "replaced by an app deploy. In Railway, confirm the Postgres service is a "
    "Database plugin (not a Dockerfile app), check its logs for "
    "'database system is ready', or delete and re-add PostgreSQL."
)


def resolve_railway_ipv4(host: str, port: int = 5432) -> str | None:
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        if infos:
            return infos[0][4][0]
    except socket.gaierror:
        return None
    return None


def postgres_connect_args(url: str) -> dict:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    port = parsed.port or 5432

    if is_railway_postgres_url(url):
        # Railway private network and TCP proxy expect plain Postgres (no SSL
        # from the client). URL-level sslmode=require breaks both paths.
        args: dict = {"sslmode": "disable"}
        if host.endswith(".railway.internal"):
            # psycopg2 often picks IPv6 first; Railway's IPv6 route can hit an
            # HTTP proxy ("received H") while IPv4 reaches Postgres.
            ipv4 = resolve_railway_ipv4(host, port)
            if ipv4:
                args["hostaddr"] = ipv4
                logger.info("Postgres IPv4 hostaddr: %s (from %s)", ipv4, host)
        return args
    return {"sslmode": "require"}


_raw_database_url = resolve_database_url()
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

Base = declarative_base()

STORAGE_SETUP_MESSAGE = (
    "Database not configured on Vercel. "
    "Create a free Postgres database (Neon or Supabase), "
    "copy the connection string, and add it as DATABASE_URL "
    "in Vercel → Project → Settings → Environment Variables, "
    "then redeploy."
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


def migrate_schema():
    if not STORAGE_READY:
        return

    inspector = inspect(engine)
    table_names = inspector.get_table_names()
    is_postgres = STORAGE_BACKEND == "postgresql"

    if "urls" in table_names and "short_links" not in table_names:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE urls RENAME TO short_links"))
        table_names = inspector.get_table_names()

    if "clicks" in table_names:
        columns = {column["name"] for column in inspector.get_columns("clicks")}
        with engine.begin() as conn:
            if "country_code" not in columns:
                conn.execute(text("ALTER TABLE clicks ADD COLUMN country_code VARCHAR"))
            if "region" not in columns:
                conn.execute(text("ALTER TABLE clicks ADD COLUMN region VARCHAR"))
            if "url_id" in columns and "short_link_id" not in columns:
                conn.execute(text("ALTER TABLE clicks RENAME COLUMN url_id TO short_link_id"))

    if "short_links" in table_names:
        columns = {column["name"] for column in inspector.get_columns("short_links")}
        with engine.begin() as conn:
            if "updated_at" not in columns:
                column_type = "TIMESTAMP WITH TIME ZONE" if is_postgres else "DATETIME"
                conn.execute(text(f"ALTER TABLE short_links ADD COLUMN updated_at {column_type}"))
                conn.execute(text("UPDATE short_links SET updated_at = created_at"))
            if "expires_at" not in columns:
                column_type = "TIMESTAMP WITH TIME ZONE" if is_postgres else "DATETIME"
                conn.execute(text(f"ALTER TABLE short_links ADD COLUMN expires_at {column_type}"))
            if "is_active" not in columns:
                default = "TRUE" if is_postgres else "1"
                conn.execute(
                    text(f"ALTER TABLE short_links ADD COLUMN is_active BOOLEAN DEFAULT {default}")
                )
                conn.execute(text("UPDATE short_links SET is_active = TRUE WHERE is_active IS NULL"))
            if "user_id" not in columns:
                conn.execute(text("ALTER TABLE short_links ADD COLUMN user_id INTEGER"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_short_links_user_id ON short_links (user_id)"))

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
