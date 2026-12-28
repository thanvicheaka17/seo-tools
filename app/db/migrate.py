"""Brings the database up to date with app/migrations when the API starts."""

from alembic import command
from alembic.config import Config

from app.core.config import BASE_DIR
from app.db.session import STORAGE_READY


def upgrade_database() -> None:
    if STORAGE_READY:
        command.upgrade(Config(BASE_DIR / "app" / "alembic.ini"), "head")
