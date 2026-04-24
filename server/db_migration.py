import sys
from alembic import command
from alembic.config import Config


def create_migration(message: str):
    alembic_cfg = Config("alembic.ini")
    command.revision(
        alembic_cfg,
        message=message,
        autogenerate=True,
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python db_migration.py 'migration message'")
        sys.exit(1)

    migration_message = sys.argv[1]
    create_migration(migration_message)