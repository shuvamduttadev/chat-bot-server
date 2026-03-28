import json
import os
import time
import uuid
import logging
from typing import Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import OpenAI, APIError, APIConnectionError, APITimeoutError

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai-support")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
OPENAI_API_KEY   = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL  = os.getenv("OPENAI_BASE_URL", "").strip() or None
OPENAI_MODEL     = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_TIMEOUT   = float(os.getenv("OPENAI_TIMEOUT", "60"))
SYSTEM_PROMPT    = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful support agent for this website. Keep answers concise and friendly.",
)
MAX_HISTORY      = int(os.getenv("MAX_HISTORY", "12"))
ALLOWED_ORIGINS  = [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()
]
UPLOAD_DIR       = os.path.join(os.path.dirname(__file__), "uploads")
ALLOWED_UPLOAD_EXTS = {
    "jpg", "jpeg", "png", "gif", "webp",
    "pdf", "doc", "docx", "xls", "xlsx", "csv", "txt",
}
MAX_UPLOAD_SIZE  = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10")) * 1024 * 1024
MAX_EXTRACT_CHARS = int(os.getenv("MAX_EXTRACT_CHARS", "8000"))

# In-memory stores  (replace with Redis / a DB in production)
UPLOADS:  Dict[str, Dict]        = {}
SESSIONS: Dict[str, List[Dict]]  = {}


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


def get_client() -> OpenAI:
    """Return a configured OpenAI client.

    Works with any OpenAI-compatible endpoint (Ollama, Azure, Groq, etc.)
    by pointing OPENAI_BASE_URL at the provider's base URL.
    """
    return OpenAI(
        api_key=OPENAI_API_KEY,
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
    """Prepend system prompt and keep only the last MAX_HISTORY turns."""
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
    """Return a plain-text excerpt for text-based files only."""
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
        name    = str(item.get("original") or item.get("stored") or "file")
        ext     = str(item.get("ext") or "")
        size    = item.get("size")
        size_s  = f"{size} bytes" if isinstance(size, int) else ""
        label   = f"- {name}"
        if ext or size_s:
            label += " (" + ", ".join(p for p in [ext, size_s] if p) + ")"
        lines.append(label)
        excerpt = str(item.get("excerpt") or "").strip()
        if excerpt:
            lines.append(f"Content from {name}:")
            lines.append(excerpt)
    return "\n".join(lines).strip()


# ---------------------------------------------------------------------------
# OpenAI streaming  — uses the Chat Completions API which is the universal
# standard supported by OpenAI, Azure OpenAI, Ollama, Groq, LM Studio, etc.
# ---------------------------------------------------------------------------

def stream_chat(messages: List[Dict], model: str):
    """Stream tokens from any OpenAI-compatible Chat Completions endpoint."""
    client = get_client()
    response = client.chat.completions.create(
        model=model,
        messages=messages,   # type: ignore[arg-type]
        stream=True,
    )
    for chunk in response:
        # chunk.choices may be empty on the final [DONE] frame
        if not chunk.choices:
            continue
        delta_content = chunk.choices[0].delta.content
        if delta_content:
            yield delta_content


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="AI Support Agent", version="2.0.0")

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

        safe    = safe_filename(filename)
        stored  = f"{safe}_{uuid.uuid4().hex}.{ext}"
        path    = os.path.join(UPLOAD_DIR, stored)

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
    # app_id kept for backwards-compatibility, not used internally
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

    # ------------------------------------------------------------------
    # Build the user turn.
    # If the request references an upload, prepend the file context so
    # the model knows what was attached — this was missing in the original.
    # ------------------------------------------------------------------
    user_content = message.strip()
    if upload_id and upload_id in UPLOADS:
        file_context = UPLOADS[upload_id].get("context", "")
        if file_context:
            user_content = f"{file_context}\n\n{user_content}"

    def event_generator():
        # Accumulate tokens so we can persist the assistant turn afterwards.
        assistant_chunks: List[str] = []

        # Add the user message only inside the generator so that a failed
        # request does not pollute the session history (fix for the
        # mutation-before-stream bug in the original code).
        session_history.append({"role": "user", "content": user_content})

        yield 'data: {"type":"status","message":"connected","session_id":"' + session_id + '"}\n\n'

        try:
            for delta in stream_chat(build_messages(session_history), active_model):
                assistant_chunks.append(delta)
                payload = json.dumps({"type": "delta", "delta": delta})
                yield f"data: {payload}\n\n"

        except (APIConnectionError, APITimeoutError) as exc:
            # Network / timeout issues — roll back the user message
            session_history.pop()
            logger.warning("Connection error: %s", exc)
            payload = json.dumps({"type": "error", "code": "connection_error", "message": str(exc)})
            yield f"data: {payload}\n\n"

        except APIError as exc:
            # API-level errors (bad model name, quota exceeded, etc.)
            session_history.pop()
            logger.error("API error %s: %s", exc.status_code, exc.message)
            payload = json.dumps({
                "type":    "error",
                "code":    "api_error",
                "status":  exc.status_code,
                "message": exc.message,
            })
            yield f"data: {payload}\n\n"

        except Exception as exc:
            session_history.pop()
            logger.exception("Unexpected error during stream")
            payload = json.dumps({"type": "error", "code": "internal_error", "message": str(exc)})
            yield f"data: {payload}\n\n"

        else:
            # Only persist the assistant reply when the stream succeeded.
            assistant_text = "".join(assistant_chunks).strip()
            if assistant_text:
                session_history.append({"role": "assistant", "content": assistant_text})

        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            # Prevent proxies / nginx from buffering SSE frames
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.delete("/api/session/{session_id}")
async def clear_session(session_id: str):
    """Clear a session's message history (useful for 'New chat' buttons)."""
    removed = SESSIONS.pop(session_id, None)
    return {"cleared": removed is not None, "session_id": session_id}


@app.get("/api/session/{session_id}")
async def get_session(session_id: str):
    """Inspect a session's current message history (useful for debugging)."""
    messages = SESSIONS.get(session_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session_id": session_id, "message_count": len(messages), "messages": messages}