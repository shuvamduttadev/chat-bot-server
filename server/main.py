import json
import os
import time
import uuid
import logging
from typing import AsyncIterator, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI, APIError, APIConnectionError, APITimeoutError, APIStatusError

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai-support")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL   = os.getenv("OPENAI_BASE_URL", "").strip() or None
OPENAI_MODEL      = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_TIMEOUT    = float(os.getenv("OPENAI_TIMEOUT", "60"))
SYSTEM_PROMPT     = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful support agent for this website. Keep answers concise and friendly.",
)
MAX_HISTORY       = int(os.getenv("MAX_HISTORY", "12"))
ALLOWED_ORIGINS   = [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()
]
UPLOAD_DIR        = os.path.join(os.path.dirname(__file__), "uploads")
ALLOWED_UPLOAD_EXTS = {
    "jpg", "jpeg", "png", "gif", "webp",
    "pdf", "doc", "docx", "xls", "xlsx", "csv", "txt",
}
MAX_UPLOAD_SIZE   = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10")) * 1024 * 1024
MAX_EXTRACT_CHARS = int(os.getenv("MAX_EXTRACT_CHARS", "8000"))

# In-memory stores (swap for Redis / DB in production)
UPLOADS:  Dict[str, Dict]       = {}
SESSIONS: Dict[str, List[Dict]] = {}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_default_headers() -> Dict[str, str]:
    raw = os.getenv("OPENAI_DEFAULT_HEADERS", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("OPENAI_DEFAULT_HEADERS must be valid JSON.") from exc
    if not isinstance(data, dict):
        raise RuntimeError("OPENAI_DEFAULT_HEADERS must be a JSON object.")
    return {str(k): str(v) for k, v in data.items()}


DEFAULT_HEADERS = parse_default_headers()


def get_async_client() -> AsyncOpenAI:
    """
    Return a fully async OpenAI-compatible client.

    FIX — GeneratorExit / threadpool crash:
    The previous code used the synchronous `OpenAI` client inside a plain
    `def` generator.  Starlette had to run that generator in a threadpool via
    iterate_in_threadpool().  When the HTTP client disconnected mid-stream,
    Starlette cancelled the async task but the sync generator in the worker
    thread never received close(), producing:
        "generator ignored GeneratorExit"
    and the subsequent ASGI ExceptionGroup.

    Using AsyncOpenAI + `async def` event_generator keeps everything on the
    event loop.  StreamingResponse iterates async generators natively —
    no threadpool, cancellation propagates cleanly.
    """
    return AsyncOpenAI(
        api_key=OPENAI_API_KEY or "sk-placeholder",
        base_url=OPENAI_BASE_URL,
        default_headers=DEFAULT_HEADERS,
        timeout=OPENAI_TIMEOUT,
    )


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

def get_session_messages(session_id: str) -> List[Dict]:
    if session_id not in SESSIONS:
        SESSIONS[session_id] = []
    return SESSIONS[session_id]


def build_messages(history: List[Dict]) -> List[Dict]:
    trimmed = history[-MAX_HISTORY:] if MAX_HISTORY > 0 else history
    return [{"role": "system", "content": SYSTEM_PROMPT}] + trimmed


# ---------------------------------------------------------------------------
# File-upload helpers
# ---------------------------------------------------------------------------

def ensure_upload_dir() -> None:
    os.makedirs(UPLOAD_DIR, exist_ok=True)


def safe_filename(name: str) -> str:
    base = os.path.splitext(name)[0]
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in base)
    return cleaned or "file"


def extract_text(path: str, ext: str) -> str:
    if ext not in ("csv", "txt"):
        return ""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return fh.read(MAX_EXTRACT_CHARS)
    except Exception:
        return ""


def build_upload_context(files: List[Dict]) -> str:
    if not files:
        return ""
    lines = ["User uploaded files:"]
    for item in files:
        name   = str(item.get("original") or item.get("stored") or "file")
        ext    = str(item.get("ext") or "")
        size   = item.get("size")
        size_s = f"{size} bytes" if isinstance(size, int) else ""
        label  = f"- {name}"
        if ext or size_s:
            label += " (" + ", ".join(p for p in [ext, size_s] if p) + ")"
        lines.append(label)
        excerpt = str(item.get("excerpt") or "").strip()
        if excerpt:
            lines.append(f"Content from {name}:")
            lines.append(excerpt)
    return "\n".join(lines).strip()


# ---------------------------------------------------------------------------
# Async streaming
# ---------------------------------------------------------------------------

async def stream_chat(messages: List[Dict], model: str) -> AsyncIterator[str]:
    """
    Async generator yielding text deltas from the Chat Completions stream.
    Running async means client disconnects cancel this cleanly via
    asyncio.CancelledError — no orphaned threadpool workers.
    """
    client = get_async_client()
    response = await client.chat.completions.create(
        model=model,
        messages=messages,  # type: ignore[arg-type]
        stream=True,
    )
    async for chunk in response:
        if not chunk.choices:
            continue
        delta_content = chunk.choices[0].delta.content
        if delta_content:
            yield delta_content


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="AI Support Agent", version="2.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/")
async def root():
    return {"status": "ok", "service": "ai-support-agent"}


@app.get("/api/health")
async def health():
    return {"status": "ok", "time": int(time.time())}


@app.post("/api/upload")
async def upload_files(files: List[UploadFile] = File(...)):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    ensure_upload_dir()
    upload_id = str(uuid.uuid4())
    saved:  List[Dict] = []
    errors: List[str]  = []

    for upload in files:
        filename = upload.filename or "file"
        ext = os.path.splitext(filename)[1].lower().lstrip(".")

        if ext not in ALLOWED_UPLOAD_EXTS:
            errors.append(f"File type not allowed: {filename}")
            continue

        data = await upload.read()
        if len(data) > MAX_UPLOAD_SIZE:
            errors.append(f"File too large: {filename}")
            continue

        safe   = safe_filename(filename)
        stored = f"{safe}_{uuid.uuid4().hex}.{ext}"
        path   = os.path.join(UPLOAD_DIR, stored)

        try:
            with open(path, "wb") as fh:
                fh.write(data)
        except Exception:
            errors.append(f"Could not save {filename}")
            continue

        excerpt = extract_text(path, ext)
        saved.append({
            "original": filename,
            "stored":   stored,
            "size":     len(data),
            "ext":      ext,
            "excerpt":  excerpt,
        })

    context = build_upload_context(saved)
    if saved:
        UPLOADS[upload_id] = {"files": saved, "context": context}

    return {
        "success":   len(errors) == 0,
        "upload_id": upload_id,
        "files":     saved,
        "errors":    errors,
    }


@app.get("/api/chat/stream")
async def chat_stream(
    message:    str           = Query(..., min_length=1),
    session_id: Optional[str] = Query(default=None),
    upload_id:  Optional[str] = Query(default=None),
    model:      Optional[str] = Query(default=None),
    app_id:     str           = Query(default=""),
):
    if not message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    if not OPENAI_API_KEY and not DEFAULT_HEADERS:
        raise HTTPException(
            status_code=500,
            detail="Missing OpenAI auth. Set OPENAI_API_KEY or OPENAI_DEFAULT_HEADERS.",
        )

    if not session_id:
        session_id = str(uuid.uuid4())

    active_model    = model or OPENAI_MODEL
    session_history = get_session_messages(session_id)

    user_content = message.strip()
    if upload_id and upload_id in UPLOADS:
        file_context = UPLOADS[upload_id].get("context", "")
        if file_context:
            user_content = f"{file_context}\n\n{user_content}"

    async def event_generator():
        """
        Async SSE generator — two bugs fixed vs the previous sync version:

        BUG 1 — GeneratorExit / threadpool:
          Old code: sync `def` generator + sync `OpenAI` client
            → Starlette ran it in iterate_in_threadpool()
            → Client disconnect cancelled the async task but the sync
              generator in the worker thread was never closed
            → "generator ignored GeneratorExit" + ASGI ExceptionGroup
          Fix: async generator + AsyncOpenAI — stays on the event loop,
          StreamingResponse iterates it natively, cancellation is clean.

        BUG 2 — AttributeError: 'APIError' has no attribute 'status_code':
          OpenAI SDK exception hierarchy:
            APIError            ← base class, only str(exc) available
              APIStatusError    ← subclass with .status_code + .response
                AuthenticationError, RateLimitError, BadRequestError, etc.
          The old code caught `APIError` and accessed .status_code/.message
          which only exist on APIStatusError, crashing with AttributeError.
          Fix: catch APIStatusError first (with .status_code), then catch
          the base APIError as a fallback (only use str(exc)).
        """
        assistant_chunks: List[str] = []
        session_history.append({"role": "user", "content": user_content})

        yield f'data: {json.dumps({"type": "status", "message": "connected", "session_id": session_id})}\n\n'

        try:
            async for delta in stream_chat(build_messages(session_history), active_model):
                assistant_chunks.append(delta)
                yield f"data: {json.dumps({'type': 'delta', 'delta': delta})}\n\n"

        except (APIConnectionError, APITimeoutError) as exc:
            # Network / timeout — no HTTP status code available
            session_history.pop()
            logger.warning("Connection/timeout error: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'code': 'connection_error', 'message': str(exc)})}\n\n"

        except APIStatusError as exc:
            # HTTP-level error — .status_code IS present on this subclass
            # e.g. 401 Unauthorized, 429 Rate Limited, 400 Bad Request
            session_history.pop()
            logger.error("API status error %s: %s", exc.status_code, exc.message)
            yield f"data: {json.dumps({'type': 'error', 'code': 'api_error', 'status': exc.status_code, 'message': exc.message})}\n\n"

        except APIError as exc:
            # Base APIError for non-HTTP SDK errors (streaming decode issues, etc.)
            # Does NOT have .status_code or .message — only str(exc).
            session_history.pop()
            logger.error("API error: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'code': 'api_error', 'message': str(exc)})}\n\n"

        except Exception as exc:
            session_history.pop()
            logger.exception("Unexpected error during stream")
            yield f"data: {json.dumps({'type': 'error', 'code': 'internal_error', 'message': str(exc)})}\n\n"

        else:
            assistant_text = "".join(assistant_chunks).strip()
            if assistant_text:
                session_history.append({"role": "assistant", "content": assistant_text})

        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":     "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.delete("/api/session/{session_id}")
async def clear_session(session_id: str):
    removed = SESSIONS.pop(session_id, None)
    return {"cleared": removed is not None, "session_id": session_id}


@app.get("/api/session/{session_id}")
async def get_session(session_id: str):
    messages = SESSIONS.get(session_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session_id": session_id, "message_count": len(messages), "messages": messages}