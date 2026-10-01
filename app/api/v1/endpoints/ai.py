"""The only AI HTTP route module; business logic lives in app.services."""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.v1.internal_auth import require_service_token
from app.core.logger import logger
from app.db.session import get_session
from app.schemas.ai_chat import ChatRequest, ChatResponse
from app.services.ingestion import service as documents
from app.services.llm import chat_service

router = APIRouter(dependencies=[Depends(require_service_token)])


@router.post("/chat", response_model=ChatResponse, tags=["AI chat"])
async def chat(request: ChatRequest, session: Session = Depends(get_session)) -> ChatResponse:
    try:
        return await chat_service.complete_chat(request, session)
    except TimeoutError as exc:
        logger.warning("Chat timed out for chatbot %s", request.chatbot_id)
        raise HTTPException(status_code=504, detail="AI request timed out") from exc
    except Exception as exc:
        from app.services.errors import ServiceError

        if isinstance(exc, ServiceError):
            raise
        logger.exception("Chat failed for chatbot %s", request.chatbot_id)
        raise HTTPException(status_code=503, detail="AI service unavailable") from exc


@router.post("/v1/knowledge/{chatbot_id}/documents", status_code=202, tags=["Knowledge"])
def upload_document(
    chatbot_id: uuid.UUID, file: UploadFile = File(...), session: Session = Depends(get_session)
) -> dict:
    return documents.upload_document(
        session,
        chatbot_id,
        fileobj=file.file,
        filename=file.filename or "",
        content_type=file.content_type,
    )


@router.get("/v1/knowledge/{chatbot_id}/documents", tags=["Knowledge"])
def list_documents(chatbot_id: uuid.UUID, session: Session = Depends(get_session)) -> list[dict]:
    return documents.list_documents(session, chatbot_id)


@router.get("/v1/knowledge/{chatbot_id}/jobs/{job_id}", tags=["Knowledge"])
def job_status(
    chatbot_id: uuid.UUID, job_id: uuid.UUID, session: Session = Depends(get_session)
) -> dict:
    return documents.job_status(session, chatbot_id, job_id)


@router.post("/v1/knowledge/{chatbot_id}/jobs/{job_id}/retry", status_code=202, tags=["Knowledge"])
def retry_job(
    chatbot_id: uuid.UUID, job_id: uuid.UUID, session: Session = Depends(get_session)
) -> dict:
    return documents.retry_job(session, chatbot_id, job_id)


@router.delete("/v1/knowledge/{chatbot_id}/documents/{file_id}", tags=["Knowledge"])
def delete_document(
    chatbot_id: uuid.UUID, file_id: uuid.UUID, session: Session = Depends(get_session)
) -> dict:
    return documents.delete_document(session, chatbot_id, file_id)
