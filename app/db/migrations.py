"""In-place upgrades for databases created by older versions."""

from sqlalchemy import inspect, text

from app.db.base import Base
from app.db.session import STORAGE_BACKEND, STORAGE_READY, engine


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
                conn.execute(
                    text("UPDATE short_links SET is_active = TRUE WHERE is_active IS NULL")
                )
            if "user_id" not in columns:
                conn.execute(text("ALTER TABLE short_links ADD COLUMN user_id INTEGER"))
                conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_short_links_user_id ON short_links (user_id)"
                    )
                )

    if "qr_codes" in table_names:
        columns = {column["name"] for column in inspector.get_columns("qr_codes")}
        with engine.begin() as conn:
            if "user_id" not in columns:
                conn.execute(text("ALTER TABLE qr_codes ADD COLUMN user_id INTEGER"))
                conn.execute(
                    text("CREATE INDEX IF NOT EXISTS ix_qr_codes_user_id ON qr_codes (user_id)")
                )

    if "users" in table_names:
        columns = {column["name"] for column in inspector.get_columns("users")}
        with engine.begin() as conn:
            if "google_id" not in columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN google_id VARCHAR"))
                conn.execute(
                    text(
                        "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_google_id ON users (google_id)"
                    )
                )
            if "auth_provider" not in columns:
                conn.execute(
                    text("ALTER TABLE users ADD COLUMN auth_provider VARCHAR DEFAULT 'local'")
                )
                conn.execute(
                    text("UPDATE users SET auth_provider = 'local' WHERE auth_provider IS NULL")
                )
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
                conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_plans_stripe_price_id ON plans (stripe_price_id)"
                    )
                )

    if "subscriptions" in table_names:
        columns = {column["name"] for column in inspector.get_columns("subscriptions")}
        with engine.begin() as conn:
            if "stripe_subscription_id" not in columns:
                conn.execute(
                    text("ALTER TABLE subscriptions ADD COLUMN stripe_subscription_id VARCHAR")
                )
                conn.execute(
                    text(
                        "CREATE UNIQUE INDEX IF NOT EXISTS ix_subscriptions_stripe_subscription_id ON subscriptions (stripe_subscription_id)"
                    )
                )

    if "users" in table_names:
        columns = {column["name"] for column in inspector.get_columns("users")}
        with engine.begin() as conn:
            if "stripe_customer_id" not in columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN stripe_customer_id VARCHAR"))
                conn.execute(
                    text(
                        "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_stripe_customer_id ON users (stripe_customer_id)"
                    )
                )
