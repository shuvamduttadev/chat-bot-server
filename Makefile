.PHONY: run dev test clean docker-build docker-up

run:
	uvicorn app.main:app --host 0.0.0.0 --port 8000

dev:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

test:
	pytest

clean:
	python - <<'PY'
import pathlib
for pattern in ["**/__pycache__", "**/*.pyc", "**/*.pyo"]:
    for path in pathlib.Path(".").glob(pattern):
        if path.is_file():
            path.unlink()
        else:
            path.rmdir()
PY

docker-build:
	docker build -t ai-support .

docker-up:
	docker compose up --build
