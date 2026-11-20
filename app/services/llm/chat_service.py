"""AI chat orchestration; HTTP adapters live under app.api."""

import asyncio
import uuid

from starlette.concurrency import run_in_threadpool

from app.core.config import CHAT_TIMEOUT_SECONDS
from app.schemas.ai_chat import ChatRequest, ChatResponse, Turn
from app.services import dynamodb as db
from app.services.errors import ServiceError
from app.services.llm.agent import generate_answer
from app.services.retrieval.retriever import retrieve


async def complete_chat(request: ChatRequest) -> ChatResponse:
    chatbot = await run_in_threadpool(db.chatbot, request.chatbot_id)
    if chatbot is None:
        raise ServiceError(404, "Chatbot not found")
    
    conversation_id = request.conversation_id or uuid.uuid4()
    history = request.history
    if request.conversation_id and not history:
        stored = await run_in_threadpool(db.conversation, request.chatbot_id, conversation_id)
        history = [Turn.model_validate(turn) for turn in stored]
    async with asyncio.timeout(CHAT_TIMEOUT_SECONDS):
        context, sources = await run_in_threadpool(retrieve, request.chatbot_id, request.message)
        answer, used = await generate_answer(
            message=request.message,
            history=history,
            context=context,
            model_id=chatbot.get("model_name"),
            region_name=chatbot.get("model_region"),
        )
    if not answer:
        raise ServiceError(503, "AI returned an empty answer")
    if request.history:
        existing = await run_in_threadpool(db.conversation, request.chatbot_id, conversation_id, 1)
        if not existing:
            for turn in request.history:
                await run_in_threadpool(
                    db.save_message, request.chatbot_id, conversation_id, turn.role, turn.content
                )
    await run_in_threadpool(db.save_message, request.chatbot_id, conversation_id, "user", request.message)
    await run_in_threadpool(db.save_message, request.chatbot_id, conversation_id, "assistant", answer)
    await run_in_threadpool(db.record_chat, request.chatbot_id)
    return ChatResponse(conversation_id=conversation_id, answer=answer, sources=sources, tools_used=used)
