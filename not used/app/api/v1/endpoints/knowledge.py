"""Internal document ingestion routes used by the Node control plane."""

import hashlib
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.v1.internal_auth import require_service_token
from app.core.config import EMBEDDING_MODEL, MAX_FILE_MB
from app.db.session import get_session
from app.models.chatbot import Chatbot
from app.models.ingestion_jobs import IngestionJob
from app.services.chatbot_file_services import (
    create_chatbot_file,
    create_ingestion_job,
    get_file,
    list_chatbot_files,
    soft_delete_chatbot_file,
)
from app.services.s3_service import upload_fileobj
from app.services.sqs_queue import enqueue_job

router = APIRouter(prefix="/knowledge", tags=["Knowledge"], dependencies=[Depends(require_service_token)])
ALLOWED_EXTS = {"pdf", "docx", "txt"}


def _chatbot(session: Session, chatbot_id: uuid.UUID) -> Chatbot:
    chatbot = session.get(Chatbot, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.status != "active":
        raise HTTPException(status_code=404, detail="Chatbot not found")
    return chatbot


@router.post("/{chatbot_id}/documents", status_code=202)
def upload_document(
    chatbot_id: uuid.UUID, file: UploadFile = File(...), session: Session = Depends(get_session)
) -> dict:
    _chatbot(session, chatbot_id)
    name = Path((file.filename or "").replace("\\", "/")).name
    ext = Path(name).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="Supported document types: pdf, docx, txt")
    digest = hashlib.sha256()
    size = 0
    while data := file.file.read(1024 * 1024):
        digest.update(data)
        size += len(data)
        if size > MAX_FILE_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Document exceeds upload limit")
    if size == 0:
        raise HTTPException(status_code=400, detail="Document is empty")
    file.file.seek(0)
    file_id = uuid.uuid4()
    key = f"chatbots/{chatbot_id}/files/{file_id}.{ext}"
    try:
        url = upload_fileobj(
            fileobj=file.file, key=key,
            content_type=file.content_type or "application/octet-stream",
        )
        record = create_chatbot_file(
            session, chatbot_id=chatbot_id, file_name=f"{file_id}.{ext}",
            original_file_name=name, s3_key=key, s3_url=url,
            mime_type=file.content_type or "application/octet-stream",
            file_extension=ext, file_size=size, content_hash=digest.hexdigest(),
            embedding_model=EMBEDDING_MODEL or None,
        )
        job = create_ingestion_job(session, chatbot_id=chatbot_id, file_id=record.id)
        enqueue_job({
            "job_id": str(job.id), "chatbot_id": str(chatbot_id),
            "file_id": str(record.id), "s3_key": key, "file_extension": ext,
        })
    except Exception as exc:
        if "job" in locals():
            job.status = "failed"
            job.error_message = "Unable to enqueue document"
            session.add(job)
            session.commit()
        raise HTTPException(status_code=503, detail="Document ingestion unavailable") from exc
    return {"file_id": str(record.id), "job_id": str(job.id), "status": "queued"}


@router.get("/{chatbot_id}/documents")
def list_documents(chatbot_id: uuid.UUID, session: Session = Depends(get_session)) -> list[dict]:
    _chatbot(session, chatbot_id)
    return [
        {"file_id": str(file.id), "name": file.original_file_name, "status": file.status,
         "chunks": file.total_chunks, "error": file.processing_error}
        for file in list_chatbot_files(session, chatbot_id=chatbot_id)
    ]


@router.get("/{chatbot_id}/jobs/{job_id}")
def job_status(chatbot_id: uuid.UUID, job_id: uuid.UUID, session: Session = Depends(get_session)) -> dict:
    _chatbot(session, chatbot_id)
    job = session.get(IngestionJob, job_id)
    if not job or job.chatbot_id != chatbot_id:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job_id": str(job.id), "status": job.status, "retry_count": job.retry_count}


@router.post("/{chatbot_id}/jobs/{job_id}/retry", status_code=202)
def retry_job(chatbot_id: uuid.UUID, job_id: uuid.UUID, session: Session = Depends(get_session)) -> dict:
    _chatbot(session, chatbot_id)
    job = session.get(IngestionJob, job_id)
    if not job or job.chatbot_id != chatbot_id:
        raise HTTPException(status_code=404, detail="Job not found")
    file = get_file(session, job.file_id)
    if (
        not file or file.chatbot_id != chatbot_id or file.deleted_at is not None
        or job.status not in {"failed", "queued"}
    ):
        raise HTTPException(status_code=409, detail="Job cannot be retried")
    try:
        enqueue_job({
            "job_id": str(job.id), "chatbot_id": str(chatbot_id),
            "file_id": str(file.id), "s3_key": file.s3_key,
            "file_extension": file.file_extension,
        })
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Ingestion queue unavailable") from exc
    job.status = "queued"
    job.error_message = None
    job.retry_count = 0
    session.add(job)
    session.commit()
    return {"job_id": str(job.id), "status": "queued"}


@router.delete("/{chatbot_id}/documents/{file_id}")
def delete_document(
    chatbot_id: uuid.UUID, file_id: uuid.UUID, session: Session = Depends(get_session)
) -> dict:
    _chatbot(session, chatbot_id)
    record = get_file(session, file_id)
    if not record or record.chatbot_id != chatbot_id or record.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Document not found")
    soft_delete_chatbot_file(session, chatbot_id=chatbot_id, file_id=file_id)
    return {"file_id": str(file_id), "status": "deleted"}
