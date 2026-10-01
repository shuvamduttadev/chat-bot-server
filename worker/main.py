"""Dedicated SQS ingestion worker entry point."""

from app.services.ingestion.processor import run_forever

if __name__ == "__main__":
    run_forever()
