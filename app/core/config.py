import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
STATIC_DIR = BASE_DIR / "static"
IS_VERCEL = bool(os.environ.get("VERCEL"))
UPLOAD_DIR = Path(
    os.environ.get("UPLOAD_DIR") or ("/tmp/uploads" if IS_VERCEL else BASE_DIR / "uploads")
)
CLONED_SITE_DIR = UPLOAD_DIR / "cloned_site"
AMP_OUTPUT_DIR = UPLOAD_DIR / "amp_output"
AMP_VALIDATOR_DIR = BASE_DIR / ".amp-validator"

API_ROOT_PATH = os.environ.get("API_ROOT_PATH", "").strip("/")
SHORT_LINK_BASE_URL = os.environ.get("SHORT_LINK_BASE_URL", "").rstrip("/")

SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production")
JWT_ALGORITHM = os.environ.get("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "480"))
ACCESS_TOKEN_COOKIE_NAME = os.environ.get("ACCESS_TOKEN_COOKIE_NAME", "access_token")
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "false").lower() == "true"
OAUTH_STATE_COOKIE_NAME = os.environ.get("OAUTH_STATE_COOKIE_NAME", "oauth_state")
PUBLIC_APP_URL = os.environ.get("PUBLIC_APP_URL", "http://localhost:9000").rstrip("/")
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.environ.get(
    "GOOGLE_REDIRECT_URI",
    f"{PUBLIC_APP_URL}/api/auth/google/callback",
)
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin")

ROLE_SUPER_ADMIN = "super_admin"
ROLE_STAFF = "staff"

PLAN_FREE = "free"
PLAN_PRO = "pro"

STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_PUBLISHABLE_KEY = os.environ.get("STRIPE_PUBLISHABLE_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
STRIPE_PRO_PRICE_ID = os.environ.get("STRIPE_PRO_PRICE_ID", "")
STRIPE_ENABLED = bool(STRIPE_SECRET_KEY and STRIPE_PUBLISHABLE_KEY)

RESERVED_PATHS = {
    "api",
    "auth",
    "login",
    "register",
    "stats",
    "all",
    "shorten",
    "dashboard",
    "docs",
    "redoc",
    "openapi.json",
    "health",
    "qr",
    "users",
    "plans",
    "subscriptions",
    "pricing",
    "webhooks",
    "clone",
    "preview",
    "cloaking",
    "amp",
    "link-shortener",
    "not-found",
}
