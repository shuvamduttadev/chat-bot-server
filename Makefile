.PHONY: run dev worker test lint format docker-build docker-up

run:
	uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

dev:
	uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

worker:
	uv run python -m worker.main

test:
	uv run pytest

lint:
	uv run ruff check app worker tests deployment
	uv run ruff format --check app/api/v1/router.py

format:
	uv run ruff format app worker tests deployment

docker-build:
	docker build -f deployment/Dockerfile -t ai-support .

docker-up:
	docker compose -f deployment/compose.yml up --build
