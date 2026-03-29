"""
AI Support Agent — FastAPI backend
===================================

Key design decisions:

1. UNIFIED ENDPOINT: Files are uploaded as part of the chat POST, not a
   separate /api/upload call. The reason a user uploads a file is to ask
   the LLM about it — so the file and the message travel together.

2. CHAT HISTORY as JSON files: history/{session_id}.json stores every turn.
   Text stored as-is. Files stored as lightweight placeholders:
     {"type":"file_ref","name":"photo.jpg","stored":"photo_abc.jpg","ext":"jpg","mime":"image/jpeg"}
   The actual bytes stay in uploads/. This means the history file never
   bloats with base64 and can be loaded cheaply.

3. ON-DEMAND base64: When building the LLM context window we read only the
   last 20 turns. For any file_ref placeholder in those turns we open the
   file from disk and base64-encode it at that moment — never earlier.
   Images → OpenAI vision content block. PDFs/text → extracted text block.

4. CONTEXT WINDOW: Only last 20 history turns are sent to the LLM API.
   System prompt always prepended. This keeps token usage bounded.

5. ASYNC throughout: AsyncOpenAI + async def generator = no threadpool,
   clean client-disconnect handling, no GeneratorExit warnings.

6. SSE over POST: The frontend uses fetch() + ReadableStream to consume
   SSE from a POST endpoint (EventSource only supports GET and cannot send
   multipart files).
"""

import base64
import json
import mimetypes
import os
import time
import uuid
import logging
from pathlib import Path
from typing import AsyncIterator, Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Form, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI, APIError, APIConnectionError, APITimeoutError, APIStatusError

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai-support")

# ─────────────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────────────

OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL   = os.getenv("OPENAI_BASE_URL", "").strip() or None
OPENAI_MODEL      = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_TIMEOUT    = float(os.getenv("OPENAI_TIMEOUT", "60"))
SYSTEM_PROMPT     = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful support agent. Answer concisely and helpfully. "
    "When the user shares files or images, analyse them and answer based on their content.",
)
CONTEXT_TURNS     = int(os.getenv("CONTEXT_TURNS", "20"))   # last N turns sent to LLM
ALLOWED_ORIGINS   = [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()
]

BASE_DIR          = Path(__file__).parent
UPLOAD_DIR        = BASE_DIR / "uploads"
HISTORY_DIR       = BASE_DIR / "history"
UPLOAD_DIR.mkdir(exist_ok=True)
HISTORY_DIR.mkdir(exist_ok=True)

ALLOWED_EXTS = {
    "jpg", "jpeg", "png", "gif", "webp",          # images  → vision
    "pdf",                                          # PDF     → text extraction
    "txt", "csv",                                   # text    → inline text
    "doc", "docx", "xls", "xlsx",                  # office  → name only (future OCR)
}
IMAGE_EXTS   = {"jpg", "jpeg", "png", "gif", "webp"}
TEXT_EXTS    = {"txt", "csv"}
MAX_FILE_MB  = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
MAX_EXTRACT  = int(os.getenv("MAX_EXTRACT_CHARS", "12000"))


# ─────────────────────────────────────────────────────────────────────────────
# OpenAI client
# ─────────────────────────────────────────────────────────────────────────────

def _parse_default_headers() -> Dict[str, str]:
    raw = os.getenv("OPENAI_DEFAULT_HEADERS", "").strip()
    if not raw:
        return {}
    data = json.loads(raw)
    return {str(k): str(v) for k, v in data.items()}

DEFAULT_HEADERS = _parse_default_headers()


def get_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=OPENAI_API_KEY or "sk-placeholder",
        base_url=OPENAI_BASE_URL,
        default_headers=DEFAULT_HEADERS,
        timeout=OPENAI_TIMEOUT,
    )


# ─────────────────────────────────────────────────────────────────────────────
# History helpers
# ─────────────────────────────────────────────────────────────────────────────

def history_path(session_id: str) -> Path:
    # Basic sanitise — only allow alphanumeric + hyphens in session IDs
    safe = "".join(c for c in session_id if c.isalnum() or c == "-")[:64]
    return HISTORY_DIR / f"{safe}.json"


def load_history(session_id: str) -> List[Dict]:
    p = history_path(session_id)
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("Corrupt history for %s, resetting", session_id)
        return []


def save_history(session_id: str, turns: List[Dict]) -> None:
    history_path(session_id).write_text(
        json.dumps(turns, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ─────────────────────────────────────────────────────────────────────────────
# File helpers
# ─────────────────────────────────────────────────────────────────────────────

def safe_stem(name: str) -> str:
    stem = Path(name).stem
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in stem) or "file"


def stored_name(original: str, ext: str) -> str:
    return f"{safe_stem(original)}_{uuid.uuid4().hex[:8]}.{ext}"


def extract_text_content(path: Path, ext: str) -> str:
    """Read plain-text/CSV files up to MAX_EXTRACT chars."""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")[:MAX_EXTRACT]
    except Exception:
        return ""


def file_to_base64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def guess_mime(ext: str, original_name: str) -> str:
    mime, _ = mimetypes.guess_type(f"x.{ext}")
    if not mime:
        mime, _ = mimetypes.guess_type(original_name)
    return mime or "application/octet-stream"


# ─────────────────────────────────────────────────────────────────────────────
# LLM context builder
# ─────────────────────────────────────────────────────────────────────────────

def _clone_content(content: Any) -> Any:
    if isinstance(content, list):
        return content.copy()
    return content


def _merge_turn_content(existing: Any, new: Any) -> Any:
    if existing is None:
        return new
    if new is None:
        return existing
    if isinstance(existing, list):
        merged = existing.copy()
        if isinstance(new, list):
            merged.extend(new)
        else:
            merged.append(new)
        return merged
    if isinstance(new, list):
        return [existing, *new]
    existing_str = str(existing).strip()
    new_str = str(new).strip()
    if existing_str and new_str:
        return f"{existing_str}\n{new_str}"
    return existing_str or new_str


def _sanitize_turns(turns: List[Dict]) -> List[Dict]:
    sanitized: List[Dict] = []
    for turn in turns:
        role = turn.get("role", "user")
        content = _clone_content(turn.get("content"))
        if sanitized and sanitized[-1].get("role") == role:
            sanitized[-1]["content"] = _merge_turn_content(
                sanitized[-1].get("content"),
                content,
            )
        else:
            sanitized.append({"role": role, "content": content})
    return sanitized


def build_llm_messages(turns: List[Dict]) -> List[Dict]:
    """
    Convert stored history turns → OpenAI messages format.

    Rules:
    - Only last CONTEXT_TURNS turns are included.
    - text parts → {"type":"text","text":"..."}
    - file_ref parts:
        image exts  → {"type":"image_url","image_url":{"url":"data:mime;base64,..."}}
        PDF         → text block with extracted content note
        txt/csv     → text block with file content
        other       → text note that file was shared
    - Base64 is generated ON DEMAND here, never stored in history.
    """
    messages: List[Dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    sanitized = _sanitize_turns(turns)
    start_idx = max(0, len(sanitized) - CONTEXT_TURNS)
    if (
        start_idx > 0
        and start_idx < len(sanitized)
        and sanitized[start_idx].get("role") == "assistant"
    ):
        start_idx = max(0, start_idx - 1)
    recent = sanitized[start_idx:]

    print(f"Building LLM messages from {(recent)} recent turns (context window {CONTEXT_TURNS})")

    for turn in recent:
        role = turn.get("role", "user")
        parts = turn.get("content", [])

        # Normalise: if content is a plain string (legacy) wrap it
        if isinstance(parts, str):
            messages.append({"role": role, "content": parts})
            continue

        content_blocks = []
        for part in parts:
            if part.get("type") == "text":
                content_blocks.append({"type": "text", "text": part["text"]})

            elif part.get("type") == "file_ref":
                ext     = part.get("ext", "")
                stored  = part.get("stored", "")
                name    = part.get("name", stored)
                mime    = part.get("mime", guess_mime(ext, name))
                fpath   = UPLOAD_DIR / stored

                if not fpath.exists():
                    # File missing from disk — add a note so the LLM isn't confused
                    content_blocks.append({
                        "type": "text",
                        "text": f"[File '{name}' was shared but is no longer available on disk]",
                    })

                elif ext in IMAGE_EXTS:
                    # Vision block — base64 encoded on demand right here
                    b64 = file_to_base64(fpath)
                    content_blocks.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"},
                    })

                elif ext == "pdf":
                    # For PDFs we add a text note; full PDF parsing needs pypdf/pdfplumber
                    # which may not be installed. Add a best-effort text extraction note.
                    content_blocks.append({
                        "type": "text",
                        "text": f"[User shared PDF: '{name}'. PDF content extraction not available in this build — ask the user to paste relevant text.]",
                    })

                elif ext in TEXT_EXTS:
                    text = extract_text_content(fpath, ext)
                    content_blocks.append({
                        "type": "text",
                        "text": f"Contents of '{name}':\n```\n{text}\n```",
                    })

                else:
                    content_blocks.append({
                        "type": "text",
                        "text": f"[User shared file: '{name}' ({ext.upper()})]",
                    })

        if content_blocks:
            # OpenAI requires string content for assistant role
            if role == "assistant":
                text_only = " ".join(
                    b["text"] for b in content_blocks if b.get("type") == "text"
                )
                messages.append({"role": role, "content": text_only})
            else:
                messages.append({"role": role, "content": content_blocks})

    return messages


# ─────────────────────────────────────────────────────────────────────────────
# Streaming
# ─────────────────────────────────────────────────────────────────────────────

async def stream_chat(messages: List[Dict], model: str) -> AsyncIterator[str]:
    client = get_client()
    response = await client.chat.completions.create(
        model=model,
        messages=messages,  # type: ignore[arg-type]
        stream=True,
    )
    async for chunk in response:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


# ─────────────────────────────────────────────────────────────────────────────
# App
# ─────────────────────────────────────────────────────────────────────────────

app = FastAPI(title="AI Support Agent", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {"status": "ok", "service": "ai-support-agent", "version": "3.0.0"}


@app.get("/api/health")
async def health():
    return {"status": "ok", "time": int(time.time())}


@app.post("/api/chat/stream")
async def chat_stream(
    message:    str                    = Form(default=""),
    session_id: Optional[str]          = Form(default=None),
    model:      Optional[str]          = Form(default=None),
    files:      Optional[List[UploadFile]] = File(default=None),
):
    """
    Unified chat + file upload endpoint.

    Accepts multipart/form-data so files and message travel together.
    Returns SSE (text/event-stream).

    The frontend must use fetch() + ReadableStream — EventSource only supports
    GET and cannot send a multipart body.

    Flow:
      1. Validate inputs.
      2. Save any uploaded files to uploads/ — record file_ref placeholders.
      3. Append user turn (text + file_refs) to history JSON.
      4. Build LLM messages from last CONTEXT_TURNS turns (files → base64 on demand).
      5. Stream LLM response via SSE.
      6. On completion, append assistant turn to history JSON.
    """
    message = (message or "").strip()
    files   = [f for f in (files or []) if f and f.filename]

    if not message and not files:
        raise HTTPException(status_code=400, detail="Message or files required.")

    if not OPENAI_API_KEY and not DEFAULT_HEADERS:
        raise HTTPException(status_code=500, detail="Missing OpenAI auth.")

    if not session_id:
        session_id = str(uuid.uuid4())

    active_model = model or OPENAI_MODEL

    # ── Step 1: save uploaded files ──────────────────────────────────────────
    file_refs: List[Dict] = []
    save_errors: List[str] = []

    for upload in files:
        original = upload.filename or "file"
        ext      = Path(original).suffix.lower().lstrip(".")

        if ext not in ALLOWED_EXTS:
            save_errors.append(f"Skipped '{original}': unsupported type .{ext}")
            continue

        data = await upload.read()
        if len(data) > MAX_FILE_MB * 1024 * 1024:
            save_errors.append(f"Skipped '{original}': exceeds {MAX_FILE_MB} MB limit")
            continue

        sname = stored_name(original, ext)
        fpath = UPLOAD_DIR / sname
        fpath.write_bytes(data)

        mime = guess_mime(ext, original)
        file_refs.append({
            "type":   "file_ref",
            "name":   original,
            "stored": sname,
            "ext":    ext,
            "mime":   mime,
            "size":   len(data),
        })
        logger.info("Saved file %s → %s (%d bytes)", original, sname, len(data))

    # ── Step 2: build and save user turn ─────────────────────────────────────
    history = load_history(session_id)

    user_content: List[Dict] = []
    if message:
        user_content.append({"type": "text", "text": message})
    for ref in file_refs:
        user_content.append(ref)  # lightweight placeholder, no base64

    user_turn = {"role": "user", "content": user_content, "ts": int(time.time())}
    history.append(user_turn)
    save_history(session_id, history)  # persist before LLM call

    # ── Step 3: build LLM context (base64 resolved on demand) ────────────────
    llm_messages = build_llm_messages(history)

    # ── Step 4: stream ────────────────────────────────────────────────────────
    async def event_generator():
        assistant_chunks: List[str] = []

        # Tell frontend the session_id and any file-save warnings
        yield f"data: {json.dumps({'type': 'status', 'message': 'connected', 'session_id': session_id, 'files': file_refs, 'warnings': save_errors})}\n\n"

        try:
            async for delta in stream_chat(llm_messages, active_model):
                assistant_chunks.append(delta)
                yield f"data: {json.dumps({'type': 'delta', 'delta': delta})}\n\n"

        except (APIConnectionError, APITimeoutError) as exc:
            # Roll back user turn — LLM never saw it
            history.pop()
            save_history(session_id, history)
            logger.warning("Connection/timeout: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'code': 'connection_error', 'message': str(exc)})}\n\n"

        except APIStatusError as exc:
            history.pop()
            save_history(session_id, history)
            logger.error("API status %s: %s", exc.status_code, exc.message)
            yield f"data: {json.dumps({'type': 'error', 'code': 'api_error', 'status': exc.status_code, 'message': exc.message})}\n\n"

        except APIError as exc:
            history.pop()
            save_history(session_id, history)
            logger.error("API error: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'code': 'api_error', 'message': str(exc)})}\n\n"

        except Exception as exc:
            history.pop()
            save_history(session_id, history)
            logger.exception("Unexpected error")
            yield f"data: {json.dumps({'type': 'error', 'code': 'internal_error', 'message': str(exc)})}\n\n"

        else:
            # Persist assistant turn only when stream completed successfully
            assistant_text = "".join(assistant_chunks).strip()
            if assistant_text:
                history.append({
                    "role":    "assistant",
                    "content": [{"type": "text", "text": assistant_text}],
                    "ts":      int(time.time()),
                })
                save_history(session_id, history)

        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/history/{session_id}")
async def get_history(session_id: str):
    """Return the full chat history for a session (for UI reload/restore)."""
    turns = load_history(session_id)
    if not turns:
        raise HTTPException(status_code=404, detail="Session not found.")
    # Strip file bytes (there are none) but include file_ref metadata for the UI
    return {"session_id": session_id, "turns": turns, "count": len(turns)}


@app.delete("/api/history/{session_id}")
async def clear_history(session_id: str):
    """Delete a session's history file (New Chat button)."""
    p = history_path(session_id)
    existed = p.exists()
    if existed:
        p.unlink()
    return {"cleared": existed, "session_id": session_id}


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "time": int(time.time())}
