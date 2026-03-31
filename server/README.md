# AI Support Agent Backend

Opinionated FastAPI backend that streams SSE-based chat responses while keeping uploads and history lightweight. The project now follows a modular structure to make it easier to extend each layer (API, services, config) independently.

## Layout

```
server/
├── app/                  # FastAPI app package (router, services, core helpers)
│   ├── api/              # Request routers (versioned)
│   ├── services/         # Business logic (history, file handling, LLM context)
│   ├── core/             # Configuration, logger, OpenAI client helpers
│   ├── schemas/          # Pydantic models (expand as needed)
│   └── tests/            # Unit tests targeting app internals
├── history/              # Serializable chat history per session
├── uploads/              # Files uploaded alongside chat turns
├── scripts/              # Small utilities (history pruning, maintenance)
├── tests/                # API-level smoke tests using FastAPI TestClient
├── .env / .env.example   # Environment variables
├── requirements.txt      # Runtime dependencies (used by Docker + CI)
├── pyproject.toml        # Build metadata (mirrors requirements)
├── Dockerfile / docker-compose.yml  # Containerized dev flow
├── Makefile              # Aliases for running, testing, cleaning
└── main.py               # Lightweight entrypoint (`uvicorn main:app` still works)
```

## Getting started

1. Copy `.env.example` to `.env` and fill in credentials (OpenAI key, optional base URL, etc.).
2. Install the dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

3. Run locally:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The root-level `main.py` still imports `app.main.app`, so the previous `uvicorn main:app` command continues to work as a compatibility shim.

## API surface

| Path | Description |
| ---- | ----------- |
| `GET /` | Service health + version payload. |
| `GET /api/health` | Production-ready health check (mirrors `/`). |
| `POST /api/chat/stream` | Multipart chat + file upload streaming endpoint (SSE). |
| `GET /api/history/{session_id}` | Stream history JSON for a session. |
| `DELETE /api/history/{session_id}` | Clear cached history file. |

## Testing & maintenance

- Run unit + API tests: `pytest`
- Prune stale histories: `python scripts/cleanup_history.py --days 7`

## Docker / Make targets

- `docker build -t ai-support .`
- `docker compose up --build`
- `make run` → starts `uvicorn app.main:app`
- `make dev` → `uvicorn` with `--reload`
- `make test` → `pytest`

## Notes

- Uploads go to `uploads/` and history JSON files live in `history/` so the LLM context builder can replay and stream the last N turns while only loading attachments on demand.
- Configuration defaults live in `app/core/config.py`, and helper services break the previous `main.py` logic into testable units.
