# AI Support Agent (FastAPI)

## Setup
1. Create `server/.env` from `server/.env.example` and add your `OPENAI_API_KEY`.
2. Install deps:

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

3. Run the server:

```powershell
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## Docs
FastAPI automatically exposes docs at:
- `http://localhost:8000/docs`
- `http://localhost:8000/openapi.json`

## Provider configuration
The backend uses the OpenAI Python SDK and supports OpenAI-compatible endpoints:

- `OPENAI_API_KEY` standard API key
- `OPENAI_BASE_URL` optional base URL override (for compatible providers)
- `OPENAI_DEFAULT_HEADERS` optional JSON object of headers
- `OPENAI_TIMEOUT` request timeout in seconds

Example:
```
OPENAI_BASE_URL=https://your-provider.example/v1
OPENAI_DEFAULT_HEADERS={"Authorization":"Bearer YOUR_KEY"}
```

## Endpoints
- `GET /`
- `GET /api/health`
- `GET /api/chat/stream?message=...&session_id=...&app_id=...&model=...`

The chat endpoint streams Server-Sent Events (SSE). Each message is sent as:

```
data: {"type":"delta","delta":"..."}
```

A final line of `data: [DONE]` indicates completion.
