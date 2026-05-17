import sys

from alembic import command, util
from alembic.config import Config


def create_migration(message: str):
    alembic_cfg = Config("alembic.ini")
    try:
        command.revision(
            alembic_cfg,
            message=message,
            autogenerate=True,
        )
    except util.CommandError as exc:
        if "Target database is not up to date" in str(exc):
            print("Error: the database is behind the current migration head.")
            print("Run `python db_upgrade.py` or `alembic upgrade head` before generating a new migration.")
            sys.exit(1)
        raise


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python db_migration.py 'migration message'")
        sys.exit(1)

    migration_message = sys.argv[1]
    create_migration(migration_message)