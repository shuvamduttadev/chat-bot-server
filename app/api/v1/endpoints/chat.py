from __future__ import annotations

import json
import time
import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError

from app.core.config import OPENAI_API_KEY, OPENAI_MODEL
from app.core.logger import logger
from app.core.openai_client import DEFAULT_HEADERS
from app.services.context import build_llm_messages
from app.services.files import persist_user_files
from app.services.history import history_path, load_history, save_history
from app.services.streaming import stream_chat

router = APIRouter(prefix="/chatbot", tags=["chatbot"])

@router.get("/health")
async def health() -> Dict:
    return {"status": "ok", "time": int(time.time())}


@router.post("/chat/stream")
async def chat_stream(
    message: str = Form(default=""),
    session_id: Optional[str] = Form(default=None),
    model: Optional[str] = Form(default=None),
    files: Optional[List[UploadFile]] = File(default=None),
) -> StreamingResponse:
    message = (message or "").strip()
    files = [upload for upload in (files or []) if upload and upload.filename]

    if not message and not files:
        raise HTTPException(status_code=400, detail="Message or files required.")

    if not OPENAI_API_KEY and not DEFAULT_HEADERS:
        raise HTTPException(status_code=500, detail="Missing OpenAI auth.")

    session_id = session_id or uuid.uuid4().hex
    active_model = model or OPENAI_MODEL

    file_refs, warnings = await persist_user_files(files)

    history = load_history(session_id)
    user_content: List[Dict] = []
    if message:
        user_content.append({"type": "text", "text": message})
    user_content.extend(file_refs)

    history.append({"role": "user", "content": user_content, "ts": int(time.time())})
    save_history(session_id, history)

    llm_messages = build_llm_messages(history)

    async def event_generator():
        assistant_chunks: List[str] = []

        status_payload = {
            "type": "status",
            "message": "connected",
            "session_id": session_id,
            "files": file_refs,
            "warnings": warnings,
        }
        yield f"data: {json.dumps(status_payload)}\n\n"

        try:
            async for delta in stream_chat(llm_messages, active_model):
                assistant_chunks.append(delta)
                yield f"data: {json.dumps({'type': 'delta', 'delta': delta})}\n\n"

        except (APIConnectionError, APITimeoutError) as exc:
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
            assistant_text = "".join(assistant_chunks).strip()
            if assistant_text:
                history.append(
                    {
                        "role": "assistant",
                        "content": [{"type": "text", "text": assistant_text}],
                        "ts": int(time.time()),
                    }
                )
                save_history(session_id, history)

        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/history/{session_id}")
async def get_history(session_id: str) -> Dict:
    turns = load_history(session_id)
    if not turns:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session_id": session_id, "turns": turns, "count": len(turns)}


@router.delete("/history/{session_id}")
async def clear_history(session_id: str) -> Dict:
    path = history_path(session_id)
    cleared = path.exists()
    if cleared:
        path.unlink()
    return {"cleared": cleared, "session_id": session_id}
