"""Run database commands with repository-relative Alembic configuration."""

import argparse
from pathlib import Path

from alembic.config import Config

from alembic import command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    migration = sub.add_parser("revision", help="Generate a migration for review")
    migration.add_argument("-m", "--message", required=True)
    upgrade = sub.add_parser("upgrade", aliases=["push"], help="Apply reviewed migrations")
    upgrade.add_argument("revision", nargs="?", default="head")
    upgrade.add_argument(
        "--sql", action="store_true", help="Print SQL without modifying a database"
    )
    downgrade = sub.add_parser("downgrade", help="Revert migrations; may delete data")
    downgrade.add_argument("revision")
    for name in ("current", "history", "heads", "check"):
        sub.add_parser(name)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    if args.action == "revision":
        command.revision(config, message=args.message, autogenerate=True)
    elif args.action in {"upgrade", "push"}:
        command.upgrade(config, args.revision, sql=args.sql)
    elif args.action == "downgrade":
        command.downgrade(config, args.revision)
    else:
        getattr(command, args.action)(config)


if __name__ == "__main__":
    main()
