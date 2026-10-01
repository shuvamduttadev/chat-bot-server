.PHONY: run dev worker test lint format docker-build docker-up db-migrate db-push db-check db-current db-history

run:
	uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

dev:
	uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

worker:
	uv run python -m worker.main

test:
	uv run pytest

lint:
	uv run ruff check app worker tests scripts deployment
	uv run ruff format --check app worker tests scripts deployment

format:
	uv run ruff format app worker tests scripts deployment

db-migrate:
	uv run python -m scripts.db revision -m "$(message)"

db-push:
	uv run python -m scripts.db upgrade

db-check:
	uv run python -m scripts.db check

db-current:
	uv run python -m scripts.db current

db-history:
	uv run python -m scripts.db history

docker-build:
	docker build -f deployment/Dockerfile -t ai-support .

docker-up:
	docker compose -f deployment/compose.yml up --build
