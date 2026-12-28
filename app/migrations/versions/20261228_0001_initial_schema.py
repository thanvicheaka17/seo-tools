"""initial schema

Creates every table. Databases made before Alembic already have some of them, so
this one migration checks what exists and only adds what is missing. Later
migrations don't need such checks.
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

DATE = sa.DateTime(timezone=True)


def _id() -> sa.Column:
    return sa.Column("id", sa.Integer(), primary_key=True)


def _created_at(name: str = "created_at") -> sa.Column:
    return sa.Column(name, DATE, server_default=sa.func.now())


# In this order, because of the foreign keys.
TABLES = {
    "users": lambda: [
        _id(),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("hashed_password", sa.String(), nullable=False),
        sa.Column("google_id", sa.String()),
        sa.Column("auth_provider", sa.String(), nullable=False),
        sa.Column("full_name", sa.String()),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("stripe_customer_id", sa.String()),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        _created_at(),
    ],
    "plans": lambda: [
        _id(),
        sa.Column("slug", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.String()),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("billing_interval", sa.String(), nullable=False),
        sa.Column("tools_json", sa.Text(), nullable=False),
        sa.Column("stripe_price_id", sa.String()),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
    ],
    "subscriptions": lambda: [
        _id(),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("plan_id", sa.Integer(), sa.ForeignKey("plans.id"), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        _created_at("started_at"),
        sa.Column("expires_at", DATE),
        sa.Column("cancelled_at", DATE),
        sa.Column("stripe_subscription_id", sa.String()),
    ],
    "short_links": lambda: [
        _id(),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("original_url", sa.String(), nullable=False),
        sa.Column("short_code", sa.String(), nullable=False),
        sa.Column("clicks", sa.Integer()),
        _created_at(),
        _created_at("updated_at"),
        sa.Column("expires_at", DATE),
        sa.Column("is_active", sa.Boolean(), nullable=False),
    ],
    "clicks": lambda: [
        _id(),
        sa.Column("short_link_id", sa.Integer(), sa.ForeignKey("short_links.id"), nullable=False),
        sa.Column("ip_address", sa.String()),
        sa.Column("country_code", sa.String()),
        sa.Column("region", sa.String()),
        sa.Column("city", sa.String()),
        sa.Column("user_agent", sa.String()),
        sa.Column("referer", sa.String()),
        sa.Column("utm_source", sa.String()),
        sa.Column("utm_medium", sa.String()),
        sa.Column("utm_campaign", sa.String()),
        _created_at("clicked_at"),
    ],
    "qr_codes": lambda: [
        _id(),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("content", sa.String(), nullable=False),
        sa.Column("image_path", sa.String(), nullable=False),
        sa.Column("downloads", sa.Integer()),
        _created_at(),
    ],
    "qr_analytics": lambda: [
        _id(),
        sa.Column("qr_id", sa.Integer(), sa.ForeignKey("qr_codes.id"), nullable=False),
        sa.Column("ip", sa.String()),
        sa.Column("country", sa.String()),
        _created_at(),
    ],
}

# (table, column, unique)
INDEXES = [
    *((table, "id", False) for table in TABLES),
    ("users", "email", True),
    ("users", "google_id", True),
    ("users", "role", False),
    ("users", "stripe_customer_id", True),
    ("plans", "slug", True),
    ("plans", "stripe_price_id", False),
    ("subscriptions", "user_id", True),
    ("subscriptions", "plan_id", False),
    ("subscriptions", "stripe_subscription_id", True),
    ("short_links", "user_id", False),
    ("short_links", "short_code", True),
    ("clicks", "short_link_id", False),
    ("qr_codes", "user_id", False),
    ("qr_analytics", "qr_id", False),
]

# Values for existing rows, when an old table gets one of these columns.
BACKFILL = {
    ("users", "auth_provider"): "'local'",
    ("users", "role"): "'staff'",
    ("short_links", "is_active"): "TRUE",
    ("short_links", "updated_at"): "created_at",
}


def upgrade() -> None:
    bind = op.get_bind()

    def table_names() -> set[str]:
        return set(sa.inspect(bind).get_table_names())

    def column_names(table: str) -> set[str]:
        return {column["name"] for column in sa.inspect(bind).get_columns(table)}

    # Names used by the first versions of the app.
    existing = table_names()
    if "urls" in existing and "short_links" not in existing:
        op.rename_table("urls", "short_links")
    if "clicks" in existing and "url_id" in column_names("clicks"):
        op.execute("ALTER TABLE clicks RENAME COLUMN url_id TO short_link_id")

    existing = table_names()
    for table, build_columns in TABLES.items():
        if table not in existing:
            op.create_table(table, *build_columns())
            continue
        present = column_names(table)
        for column in build_columns():
            if column.name in present:
                continue
            # Existing rows have no value, and SQLite refuses non-constant defaults.
            op.add_column(table, sa.Column(column.name, column.type, nullable=True))
            value = BACKFILL.get((table, column.name))
            if value:
                op.execute(f"UPDATE {table} SET {column.name} = {value}")

    for table, column, unique in INDEXES:
        name = f"ix_{table}_{column}"
        if name not in {index["name"] for index in sa.inspect(bind).get_indexes(table)}:
            op.create_index(name, table, [column], unique=unique)


def downgrade() -> None:
    raise NotImplementedError("This would delete all data. Restore a backup instead.")
