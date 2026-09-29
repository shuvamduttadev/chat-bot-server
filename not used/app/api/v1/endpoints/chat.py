import asyncio
import time
import uuid
from typing import Dict, Optional

from fastapi import APIRouter, Depends, Form, HTTPException
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError
from sqlalchemy.orm import Session

from app.core.config import OPENAI_API_KEY, OPENAI_MODEL
from app.core.logger import logger
from app.core.openai_client import DEFAULT_HEADERS
from app.db.session import engine, get_session
from app.services.chatbot_services import (
    add_message,
    chatbot_channel_name,
    get_chatbot_by_id,
    get_or_create_conversation,
    list_messages,
)
from app.services.context import build_llm_messages
from app.services.pusher_services import pusher_trigger
from app.services.streaming import stream_chat
from app.schemas.chatbot_types import WidgetChatRequest, WidgetChatResponse

router = APIRouter(prefix="/chatbot", tags=["chatbot"])


@router.get("/health")
async def health() -> Dict:
    return {"status": "ok", "time": int(time.time())}


async def _chat_payload(
    message: str = Form(default=""),
    session_id: Optional[str] = Form(default=None),
    user_identifier: Optional[str] = Form(default=None),
    model: Optional[str] = Form(default=None),
) -> WidgetChatRequest:
    return WidgetChatRequest(
        message=message,
        session_id=session_id,
        user_identifier=user_identifier,
        model=model,
    )


async def _stream_and_publish(
    *,
    chatbot_id: uuid.UUID,
    conversation_id: uuid.UUID,
    channel_name: str,
    active_model: str,
) -> None:
    from sqlalchemy.orm import Session as SQLSession

    assistant_chunks: list[str] = []

    with SQLSession(engine) as session:
        messages = list_messages(session, conversation_id=conversation_id, limit=500, offset=0)
        turns = [{"role": m.role, "content": m.content} for m in messages]
        llm_messages = build_llm_messages(turns)

    pusher_trigger(
        channel=channel_name,
        event="status",
        data={"type": "status", "message": "connected", "chatbot_id": str(chatbot_id), "conversation_id": str(conversation_id)},
    )

    try:
        async for delta in stream_chat(llm_messages, active_model):
            assistant_chunks.append(delta)
            pusher_trigger(
                channel=channel_name,
                event="delta",
                data={"type": "delta", "delta": delta, "conversation_id": str(conversation_id)},
            )

    except (APIConnectionError, APITimeoutError) as exc:
        logger.warning("LLM connection/timeout: %s", exc)
        pusher_trigger(channel=channel_name, event="error", data={"type": "error", "code": "connection_error", "message": str(exc)})

    except APIStatusError as exc:
        logger.error("LLM API status %s: %s", exc.status_code, exc.message)
        pusher_trigger(
            channel=channel_name,
            event="error",
            data={"type": "error", "code": "api_error", "status": exc.status_code, "message": exc.message},
        )

    except APIError as exc:
        logger.error("LLM API error: %s", exc)
        pusher_trigger(channel=channel_name, event="error", data={"type": "error", "code": "api_error", "message": str(exc)})

    except Exception as exc:
        logger.exception("Unexpected chat error")
        pusher_trigger(channel=channel_name, event="error", data={"type": "error", "code": "internal_error", "message": str(exc)})

    else:
        assistant_text = "".join(assistant_chunks).strip()
        if assistant_text:
            with SQLSession(engine) as session:
                add_message(session, conversation_id=conversation_id, role="assistant", content=assistant_text)
        pusher_trigger(channel=channel_name, event="done", data={"type": "done", "conversation_id": str(conversation_id)})


@router.post("/{chatbot_id}/chat", response_model=WidgetChatResponse)
async def chat_widget(
    chatbot_id: uuid.UUID,
    payload: WidgetChatRequest = Depends(_chat_payload),
    session: Session = Depends(get_session),
):
    message = (payload.message or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message required.")

    if not OPENAI_API_KEY and not DEFAULT_HEADERS:
        raise HTTPException(status_code=500, detail="Missing OpenAI auth.")

    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Chatbot not found.")
    if chatbot.status != "active":
        raise HTTPException(status_code=400, detail="Chatbot is not active.")

    session_id = payload.session_id or uuid.uuid4().hex
    conversation = get_or_create_conversation(
        session,
        chatbot_id=chatbot_id,
        session_id=session_id,
        user_identifier=payload.user_identifier,
    )

    add_message(session, conversation_id=conversation.id, role="user", content=message)

    channel_name = chatbot_channel_name(chatbot_id, conversation.id)
    active_model = payload.model or chatbot.model_name or OPENAI_MODEL

    asyncio.create_task(
        _stream_and_publish(
            chatbot_id=chatbot_id,
            conversation_id=conversation.id,
            channel_name=channel_name,
            active_model=active_model,
        )
    )

    return WidgetChatResponse(
        chatbot_id=chatbot_id,
        session_id=session_id,
        conversation_id=conversation.id,
        channel_name=channel_name,
    )
