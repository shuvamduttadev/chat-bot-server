"""The only AI HTTP route module; business logic lives in app.services."""

import uuid

from botocore.exceptions import BotoCoreError
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.logger import logger
from app.schemas.ai_chat import ChatbotConfig, ChatRequest, ChatResponse
from app.services import bedrock
from app.services import dynamodb as db
from app.services.ingestion import service as documents
from app.services.llm import chat_service

router = APIRouter()


@router.get("/v1/bedrock/models", tags=["AI chat"])
def list_bedrock_models() -> list[dict[str, str]]:
    try:
        return bedrock.list_available_models()
    except BotoCoreError as exc:
        logger.exception("Unable to list Bedrock models")
        raise HTTPException(status_code=502, detail="Unable to retrieve Bedrock models") from exc


@router.put("/v1/chatbots/{chatbot_id}", tags=["AI chat"])
def put_chatbot(chatbot_id: uuid.UUID, config: ChatbotConfig) -> dict:
    db.put(chatbot_id, "CONFIG", {"id": str(chatbot_id), **config.model_dump()})
    return {"chatbot_id": str(chatbot_id), "status": config.status}


@router.get("/v1/chatbots/{chatbot_id}/conversations/{conversation_id}", tags=["AI chat"])
def conversation(chatbot_id: uuid.UUID, conversation_id: uuid.UUID) -> list[dict]:
    if not db.chatbot(chatbot_id):
        raise HTTPException(status_code=404, detail="Chatbot not found")
    return db.conversation(chatbot_id, conversation_id, limit=100)


@router.get("/v1/chatbots/{chatbot_id}/analytics", tags=["AI chat"])
def analytics(chatbot_id: uuid.UUID) -> dict:
    if not db.chatbot(chatbot_id):
        raise HTTPException(status_code=404, detail="Chatbot not found")
    item = db.get(chatbot_id, "ANALYTICS") or {}
    return {"chat_count": int(item.get("chat_count", 0)), "updated_at": item.get("updated_at")}


@router.post("/chat", response_model=ChatResponse, tags=["AI chat"])
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        return await chat_service.complete_chat(request)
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
    chatbot_id: uuid.UUID, file: UploadFile = File(...)
) -> dict:
    return documents.upload_document(
        chatbot_id,
        fileobj=file.file,
        filename=file.filename or "",
        content_type=file.content_type,
    )


@router.get("/v1/knowledge/{chatbot_id}/documents", tags=["Knowledge"])
def list_documents(chatbot_id: uuid.UUID) -> list[dict]:
    return documents.list_documents(chatbot_id)


@router.get("/v1/knowledge/{chatbot_id}/jobs/{job_id}", tags=["Knowledge"])
def job_status(
    chatbot_id: uuid.UUID, job_id: uuid.UUID
) -> dict:
    return documents.job_status(chatbot_id, job_id)


@router.post("/v1/knowledge/{chatbot_id}/jobs/{job_id}/retry", status_code=202, tags=["Knowledge"])
def retry_job(
    chatbot_id: uuid.UUID, job_id: uuid.UUID
) -> dict:
    return documents.retry_job(chatbot_id, job_id)


@router.delete("/v1/knowledge/{chatbot_id}/documents/{file_id}", tags=["Knowledge"])
def delete_document(
    chatbot_id: uuid.UUID, file_id: uuid.UUID
) -> dict:
    return documents.delete_document(chatbot_id, file_id)
