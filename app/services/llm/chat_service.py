"""AI chat orchestration; HTTP adapters live under app.api."""

import asyncio

from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import CHAT_TIMEOUT_SECONDS
from app.models.chatbot import Chatbot
from app.schemas.ai_chat import ChatRequest, ChatResponse
from app.services.errors import ServiceError
from app.services.llm.agent import generate_answer
from app.services.retrieval.retriever import retrieve


async def complete_chat(request: ChatRequest, session: Session) -> ChatResponse:
    chatbot = session.get(Chatbot, request.chatbot_id)
    if chatbot is None or chatbot.deleted_at is not None or chatbot.status != "active":
        raise ServiceError(404, "Chatbot not found")
    async with asyncio.timeout(CHAT_TIMEOUT_SECONDS):
        context, sources = await run_in_threadpool(retrieve, request.chatbot_id, request.message)
        answer, used = await generate_answer(
            message=request.message,
            history=request.history,
            context=context,
            model_id=chatbot.model_name,
            region_name=chatbot.model_region,
        )
    if not answer:
        raise ServiceError(503, "AI returned an empty answer")
    return ChatResponse(answer=answer, sources=sources, tools_used=used)
