import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.v1.internal_auth import require_service_token
from app.core.config import CHAT_TIMEOUT_SECONDS
from app.core.logger import logger
from app.db.session import get_session
from app.models.chatbot import Chatbot
from app.schemas.ai_chat import ChatRequest, ChatResponse
from app.services.agent import generate_answer
from app.services.knowledge import retrieve

router = APIRouter(tags=["AI chat"], dependencies=[Depends(require_service_token)])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, session: Session = Depends(get_session)) -> ChatResponse:
    chatbot = session.get(Chatbot, request.chatbot_id)
    if chatbot is None or chatbot.deleted_at is not None or chatbot.status != "active":
        raise HTTPException(status_code=404, detail="Chatbot not found")
    try:
        async with asyncio.timeout(CHAT_TIMEOUT_SECONDS):
            context, sources = await run_in_threadpool(
                retrieve, request.chatbot_id, request.message
            )
            answer, used = await generate_answer(
                message=request.message, history=request.history, context=context,
                model_id=chatbot.model_name, region_name=chatbot.model_region,
            )
    except TimeoutError as exc:
        logger.warning("Chat timed out for chatbot %s", request.chatbot_id)
        raise HTTPException(status_code=504, detail="AI request timed out") from exc
    except Exception as exc:
        logger.exception("Chat failed for chatbot %s", request.chatbot_id)
        raise HTTPException(status_code=503, detail="AI service unavailable") from exc
    if not answer:
        raise HTTPException(status_code=503, detail="AI returned an empty answer")
    return ChatResponse(answer=answer, sources=sources, tools_used=used)
