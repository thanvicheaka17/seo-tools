"""Write a migration for the changes made in app/models:

    python -m app.db.new_migration "add title to short links"

The models are compared with an empty database built from the existing migrations,
so your own database is neither read nor changed.
"""

import os
import sys
import tempfile
from pathlib import Path


def main() -> None:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        raise SystemExit('Usage: python -m app.db.new_migration "what changes"')

    with tempfile.TemporaryDirectory() as folder:
        # Set before app.db.session is imported, which happens in migrations/env.py.
        os.environ["DATABASE_URL"] = f"sqlite:///{folder}/empty.db"
        os.environ.pop("DATABASE_PRIVATE_URL", None)  # would win over DATABASE_URL

        from alembic import command
        from alembic.config import Config

        app_dir = Path(__file__).resolve().parents[1]
        config = Config(app_dir / "alembic.ini")
        versions = app_dir / "migrations" / "versions"
        number = f"{len(list(versions.glob('*.py'))) + 1:04d}"

        command.upgrade(config, "head")
        script = command.revision(config, sys.argv[1], autogenerate=True, rev_id=number)

    # Docker runs this as root; give the file to whoever owns the folder.
    owner = versions.stat()
    if os.geteuid() == 0:
        os.chown(script.path, owner.st_uid, owner.st_gid)


if __name__ == "__main__":
    main()
