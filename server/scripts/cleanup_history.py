"""Utility to purge session history files older than a retention window."""

from argparse import ArgumentParser
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORY_DIR = ROOT / "history"


def main() -> None:
    parser = ArgumentParser(description="Prune chat history files.")
    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="Delete history files older than this many days.",
    )
    args = parser.parse_args()

    retention = datetime.utcnow() - timedelta(days=args.days)
    kept = deleted = 0

    for entry in HISTORY_DIR.glob("*.json"):
        if entry.stat().st_mtime < retention.timestamp():
            entry.unlink()
            deleted += 1
        else:
            kept += 1

    print(f"Pruned {deleted} history files, {kept} remaining within {args.days} days.")


if __name__ == "__main__":
    main()
