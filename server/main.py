import json
import os
import time
import uuid
import logging
from typing import Dict, List

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import OpenAI

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai-support")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "").strip() or None
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5")
OPENAI_TIMEOUT = float(os.getenv("OPENAI_TIMEOUT", "60"))
SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful support agent for this website. Keep answers concise and friendly.",
)
MAX_HISTORY = int(os.getenv("MAX_HISTORY", "12"))
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",")
    if origin.strip()
]
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
ALLOWED_UPLOAD_EXTS = {
    "jpg",
    "jpeg",
    "png",
    "gif",
    "webp",
    "pdf",
    "doc",
    "docx",
    "xls",
    "xlsx",
    "csv",
    "txt",
}
MAX_UPLOAD_SIZE = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10")) * 1024 * 1024
MAX_EXTRACT_CHARS = int(os.getenv("MAX_EXTRACT_CHARS", "8000"))
UPLOADS: Dict[str, Dict[str, object]] = {}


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
    return {str(key): str(value) for key, value in data.items()}


default_headers = parse_default_headers()


def get_client() -> OpenAI:
    return OpenAI(
        api_key=OPENAI_API_KEY,
        base_url=OPENAI_BASE_URL,
        default_headers=default_headers,
        timeout=OPENAI_TIMEOUT,
    )


app = FastAPI(title="AI Support Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SessionMessages = List[Dict[str, str]]
SESSIONS: Dict[str, SessionMessages] = {}


def get_session_messages(session_id: str) -> SessionMessages:
    if session_id not in SESSIONS:
        SESSIONS[session_id] = []
    return SESSIONS[session_id]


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
        with open(path, "r", encoding="utf-8", errors="ignore") as file:
            return file.read(MAX_EXTRACT_CHARS)
    except Exception:
        return ""


def build_upload_context(files: List[Dict[str, object]]) -> str:
    if not files:
        return ""
    lines = ["User uploaded files:"]
    for item in files:
        name = str(item.get("original") or item.get("stored") or "file")
        ext = str(item.get("ext") or "")
        size = item.get("size")
        size_str = f"{size} bytes" if isinstance(size, int) else ""
        label = f"- {name}"
        if ext or size_str:
            label += " (" + ", ".join(part for part in [ext, size_str] if part) + ")"
        lines.append(label)
        excerpt = str(item.get("excerpt") or "").strip()
        if excerpt:
            lines.append(f"Content from {name}:")
            lines.append(excerpt)
    return "\n".join(lines).strip()


def build_input(messages: SessionMessages) -> List[Dict[str, str]]:
    trimmed = messages[-MAX_HISTORY:] if MAX_HISTORY > 0 else messages
    return [{"role": "system", "content": SYSTEM_PROMPT}] + trimmed


def stream_openai(input_items: List[Dict[str, str]], model: str):
    client = get_client()
    stream = client.responses.create(
        model=model,
        input=input_items,
        stream=True,
    )
    for event in stream:
        event_type = getattr(event, "type", None)
        if event_type == "response.output_text.delta":
            delta = getattr(event, "delta", "")
            if delta:
                yield delta
        elif event_type in ("response.completed", "response.failed", "error"):
            break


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
    saved: List[Dict[str, object]] = []
    errors: List[str] = []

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

        safe = safe_filename(filename)
        stored = f"{safe}_{uuid.uuid4().hex}.{ext}"
        path = os.path.join(UPLOAD_DIR, stored)

        try:
            with open(path, "wb") as file:
                file.write(data)
        except Exception:
            errors.append(f"Could not save {filename}")
            continue

        excerpt = extract_text(path, ext)
        saved.append(
            {
                "original": filename,
                "stored": stored,
                "size": len(data),
                "ext": ext,
                "excerpt": excerpt,
            }
        )

    context = build_upload_context(saved)
    if saved:
        UPLOADS[upload_id] = {"files": saved, "context": context}

    return {
        "success": len(errors) == 0,
        "upload_id": upload_id,
        "files": saved,
        "errors": errors,
    }


@app.get("/api/chat/stream")
async def chat_stream(
    message: str = Query(..., min_length=1),
    session_id: str | None = Query(default=None),
    app_id: str = Query(default=""),
    upload_id: str | None = Query(default=None),
    model: str | None = Query(default=None),
):
    if not message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    if not OPENAI_API_KEY and not default_headers:
        raise HTTPException(
            status_code=500,
            detail="Missing OpenAI auth. Set OPENAI_API_KEY or OPENAI_DEFAULT_HEADERS.",
        )

    if not session_id:
        session_id = str(uuid.uuid4())

    active_model = model or OPENAI_MODEL

    session_messages = get_session_messages(session_id)
    session_messages.append({"role": "user", "content": message.strip()})

    def event_generator():
        assistant_chunks: List[str] = []
        yield "data: {\"type\":\"status\",\"message\":\"connected\"}\n\n"
        try:
            for delta in stream_openai(build_input(session_messages), active_model):
                assistant_chunks.append(delta)
                payload = json.dumps({"type": "delta", "delta": delta})
                yield f"data: {payload}\n\n"
        except Exception as exc:
            logger.exception("Upstream error")
            payload = json.dumps({"type": "error", "message": str(exc)})
            yield f"data: {payload}\n\n"
        finally:
            assistant_text = "".join(assistant_chunks).strip()
            if assistant_text:
                session_messages.append({"role": "assistant", "content": assistant_text})
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")






