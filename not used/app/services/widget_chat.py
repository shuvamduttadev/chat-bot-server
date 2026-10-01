"""Generate replies once, persist them, and publish versioned SNS events."""

import uuid
from collections.abc import AsyncIterator

from starlette.concurrency import run_in_threadpool

from app.core.config import CONTEXT_TURNS, SNS_CHUNK_SIZE
from app.core.logger import logger
from app.db.session import SessionLocal
from app.services.chatbot_services import add_message, list_messages
from app.services.context import build_llm_messages
from app.services.rag_retrieval import build_rag_system_prompt
from app.services.sns_service import publish_chat_event
from app.services.streaming import stream_chat


def _load_context(conversation_id, chatbot_id, user_message):
    # Each thread owns its session; release connections before streaming starts.
    with SessionLocal() as session:
        messages = list_messages(
            session, conversation_id=conversation_id, limit=CONTEXT_TURNS, newest=True
        )
        turns = [{"role": m.role, "content": m.content or ""} for m in messages]
        prompt = build_rag_system_prompt(
            session=session, chatbot_id=chatbot_id, user_message=user_message
        )
        return build_llm_messages(turns, system_prompt=prompt)


def _save_reply(conversation_id, content):
    with SessionLocal() as session:
        message = add_message(
            session, conversation_id=conversation_id, role="assistant", content=content
        )
        return str(message.id)


async def reply_events(
    conversation_id: uuid.UUID,
    chatbot_id: uuid.UUID,
    message_id: uuid.UUID,
    user_message: str,
    model_id: str | None = None,
    region_name: str | None = None,
) -> AsyncIterator[dict]:
    sequence = 0

    async def emit(event, data):
        nonlocal sequence
        current = sequence
        sequence += 1
        try:
            await run_in_threadpool(
                publish_chat_event,
                chatbot_id=chatbot_id,
                conversation_id=conversation_id,
                message_id=message_id,
                event=event,
                sequence=current,
                data=data,
            )
        except Exception:
            # Notification outages must not discard an otherwise successful reply.
            # Consumers can recover persisted replies through the history endpoint.
            logger.exception("SNS delivery failed for message %s sequence %s", message_id, current)
        return {"event": event, "sequence": current, "message_id": str(message_id), "data": data}

    yield await emit("status", {"status": "processing"})
    chunks = []
    pending = ""
    stream = None
    try:
        messages = await run_in_threadpool(_load_context, conversation_id, chatbot_id, user_message)
        stream = stream_chat(messages, model_id, region_name)
        async for delta in stream:
            chunks.append(delta)
            pending += delta
            # Batch token deltas to avoid one billable SNS request per token.
            while len(pending) >= SNS_CHUNK_SIZE:
                text, pending = pending[:SNS_CHUNK_SIZE], pending[SNS_CHUNK_SIZE:]
                yield await emit("message.chunk", {"chunk": text, "is_final": False})
        if pending:
            yield await emit("message.chunk", {"chunk": pending, "is_final": False})
        content = "".join(chunks).strip()
        if not content:
            raise RuntimeError("Bedrock returned no assistant text.")
        assistant_id = await run_in_threadpool(_save_reply, conversation_id, content)
    except Exception:
        logger.exception("Bedrock reply failed for conversation %s", conversation_id)
        yield await emit(
            "message.error", {"code": "CHAT_FAILED", "message": "Unable to complete the reply."}
        )
        yield await emit("message.completed", {"status": "failed", "is_final": True})
    else:
        yield await emit(
            "message.completed",
            {"status": "completed", "is_final": True, "assistant_message_id": assistant_id},
        )
    finally:
        if stream is not None:
            await stream.aclose()


async def stream_widget_reply(
    conversation_id, chatbot_id, message_id, user_message, model_id=None, region_name=None
):
    async for _ in reply_events(
        conversation_id, chatbot_id, message_id, user_message, model_id, region_name
    ):
        pass
