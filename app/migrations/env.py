"""Connects Alembic to the app's database and models."""

from alembic import context

import app.models  # noqa: F401  (registers the tables on Base.metadata)
from app.db.base import Base
from app.db.session import engine


def include_object(_object, _name, type_, reflected, compare_to) -> bool:
    # --autogenerate must not drop tables without a model: old databases still
    # hold data in some, such as "urls". Write op.drop_table() by hand instead.
    return not (type_ == "table" and reflected and compare_to is None)


if context.is_offline_mode():
    raise SystemExit("--sql is not supported: migrations need to look at the database.")

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        include_object=include_object,
        render_as_batch=True,  # SQLite can't change or drop most columns directly
    )
    with context.begin_transaction():
        context.run_migrations()
