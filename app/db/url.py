"""Finds the database URL in the environment and adapts it to the host."""

import logging
import os
import socket
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

logger = logging.getLogger("uvicorn.error")

IS_RAILWAY = bool(os.environ.get("RAILWAY_ENVIRONMENT"))

RAILWAY_PUBLIC_PROXY_MESSAGE = (
    "This API is using Railway's public Postgres proxy (*.proxy.rlwy.net), which is "
    "not responding with Postgres wire protocol. On the API service, add "
    "DATABASE_PRIVATE_URL=${{Postgres.DATABASE_PRIVATE_URL}} (or re-link Postgres "
    "in the Railway dashboard) and redeploy."
)

RAILWAY_INTERNAL_PROXY_MESSAGE = (
    "Postgres at postgres.railway.internal returned HTTP instead of the Postgres "
    "protocol. This usually means the Postgres service is misconfigured or was "
    "replaced by an app deploy. In Railway, confirm the Postgres service is a "
    "Database plugin (not a Dockerfile app), check its logs for "
    "'database system is ready', or delete and re-add PostgreSQL."
)

SUPABASE_POOLER_MESSAGE = (
    "Supabase direct connection (db.*.supabase.co:5432) does not work on Vercel. "
    "In Supabase → Project Settings → Database → Connection string, "
    "set Mode to Transaction, copy the URI (port 6543, host *.pooler.supabase.com), "
    "and update DATABASE_URL in Vercel, then redeploy."
)

STORAGE_SETUP_MESSAGE = (
    "Database not configured on Vercel. "
    "Create a free Postgres database (Neon or Supabase), "
    "copy the connection string, and add it as DATABASE_URL "
    "in Vercel → Project → Settings → Environment Variables, "
    "then redeploy."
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
        if key.lower() not in ("sslmode", "sslnegotiation", "sslcert", "sslkey", "sslrootcert")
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


def is_supabase_direct_url(url: str) -> bool:
    return "db." in url and ".supabase.co" in url and ":5432" in url
