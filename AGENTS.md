# Repository Guidelines

## Project Structure & Module Organization

- `app/api/v1/endpoints/` contains FastAPI routes; `app/services/` holds business logic and external integrations.
- `app/schemas/` defines SQLModel database models; `app/types/` contains API data models. Configuration lives in `app/core/`, and database setup in `app/db/`.
- `worker/main.py` processes queued file ingestion for retrieval-augmented chat. `alembic/versions/` contains database migrations.
- `tests/` contains route and service tests; `app/tests/` covers internal helpers.
- `deployment/` and `.github/workflows/` contain deployment infrastructure and automation. `scripts/` contains maintenance utilities. `uploads/` and `history/` are ignored runtime data directories.

## Build, Test, and Development Commands

Use Python 3.14 or newer, as required by `pyproject.toml`, with an activated virtual environment.

- `pip install -r requirements.txt`: install dependencies used by the container setup.
- `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`: run the development API.
- `python -m worker.main`: start the ingestion worker after configuring its external services.
- `alembic upgrade head`: apply migrations to the configured database.
- `python -m pytest`: run the test suite.
- `docker compose up --build`: build and start the API, PostgreSQL, and Qdrant; Redis and the worker require separate setup.

The Makefile also provides `run`, `dev`, `test`, and `docker-build` targets.

## Coding Style & Naming Conventions

Use four-space indentation, snake_case for modules and functions, PascalCase for classes, and UPPER_CASE for constants. Follow nearby code and add type hints to new interfaces. Keep request handling in endpoints and reusable logic in services. Add Alembic migrations for database schema changes. No formatter or linter is configured in `pyproject.toml`.

## Testing Guidelines

Use pytest with `test_*.py` files and `test_*` functions; route tests use FastAPI TestClient. Add regression tests for changed behavior. Run focused checks with `python -m pytest tests/test_routes.py`. Database-backed tests use the configured engine, so use a dedicated test database with migrations applied. No coverage threshold is configured.

## Commit & Pull Request Guidelines

Recent commits use short, descriptive subjects such as `files delete route added`; no formal prefix convention is evident. Keep commits focused. PRs should explain behavior changes, reference relevant issues, report validation, and identify migration or configuration requirements. Include request/response examples for API changes.

## Security & Configuration

Configure `.env` using variables in `app/core/config.py`. Never commit credentials, uploaded files, or chat histories. Set explicit JWT and widget secrets before deployment.
