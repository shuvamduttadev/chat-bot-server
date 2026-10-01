"""Document lifecycle and SQS handoff for the internal AI API."""

import hashlib
import uuid
from pathlib import Path
from typing import BinaryIO

from sqlalchemy.orm import Session

from app.core.config import EMBEDDING_MODEL, MAX_FILE_MB
from app.models.chatbot import Chatbot
from app.models.ingestion_jobs import IngestionJob
from app.services.errors import ServiceError
from app.services.ingestion.queue import enqueue_job
from app.services.ingestion.repository import (
    create_chatbot_file,
    create_ingestion_job,
    get_file,
    list_chatbot_files,
    soft_delete_chatbot_file,
)
from app.services.ingestion.storage import upload_fileobj

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}


def require_chatbot(session: Session, chatbot_id: uuid.UUID) -> Chatbot:
    chatbot = session.get(Chatbot, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.status != "active":
        raise ServiceError(404, "Chatbot not found")
    return chatbot


def upload_document(
    session: Session,
    chatbot_id: uuid.UUID,
    *,
    fileobj: BinaryIO,
    filename: str,
    content_type: str | None,
) -> dict:
    require_chatbot(session, chatbot_id)
    name = Path(filename.replace("\\", "/")).name
    extension = Path(name).suffix.lower().lstrip(".")
    if extension not in ALLOWED_EXTENSIONS:
        raise ServiceError(400, "Supported document types: pdf, docx, txt")
    digest = hashlib.sha256()
    size = 0
    while data := fileobj.read(1024 * 1024):
        digest.update(data)
        size += len(data)
        if size > MAX_FILE_MB * 1024 * 1024:
            raise ServiceError(413, "Document exceeds upload limit")
    if size == 0:
        raise ServiceError(400, "Document is empty")
    fileobj.seek(0)
    file_id = uuid.uuid4()
    key = f"chatbots/{chatbot_id}/files/{file_id}.{extension}"
    try:
        url = upload_fileobj(
            fileobj=fileobj, key=key, content_type=content_type or "application/octet-stream"
        )
        record = create_chatbot_file(
            session,
            chatbot_id=chatbot_id,
            file_name=f"{file_id}.{extension}",
            original_file_name=name,
            s3_key=key,
            s3_url=url,
            mime_type=content_type or "application/octet-stream",
            file_extension=extension,
            file_size=size,
            content_hash=digest.hexdigest(),
            embedding_model=EMBEDDING_MODEL or None,
        )
        job = create_ingestion_job(session, chatbot_id=chatbot_id, file_id=record.id)
        enqueue_job(
            {
                "job_id": str(job.id),
                "chatbot_id": str(chatbot_id),
                "file_id": str(record.id),
                "s3_key": key,
                "file_extension": extension,
            }
        )
    except Exception as exc:
        if "job" in locals():
            job.status = "failed"
            job.error_message = "Unable to enqueue document"
            session.add(job)
            session.commit()
        raise ServiceError(503, "Document ingestion unavailable") from exc
    return {"file_id": str(record.id), "job_id": str(job.id), "status": "queued"}


def list_documents(session: Session, chatbot_id: uuid.UUID) -> list[dict]:
    require_chatbot(session, chatbot_id)
    return [
        {
            "file_id": str(file.id),
            "name": file.original_file_name,
            "status": file.status,
            "chunks": file.total_chunks,
            "error": file.processing_error,
        }
        for file in list_chatbot_files(session, chatbot_id=chatbot_id)
    ]


def job_status(session: Session, chatbot_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    require_chatbot(session, chatbot_id)
    job = session.get(IngestionJob, job_id)
    if not job or job.chatbot_id != chatbot_id:
        raise ServiceError(404, "Job not found")
    return {"job_id": str(job.id), "status": job.status, "retry_count": job.retry_count}


def retry_job(session: Session, chatbot_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    require_chatbot(session, chatbot_id)
    job = session.get(IngestionJob, job_id)
    if not job or job.chatbot_id != chatbot_id:
        raise ServiceError(404, "Job not found")
    file = get_file(session, job.file_id)
    if (
        not file
        or file.chatbot_id != chatbot_id
        or file.deleted_at is not None
        or job.status not in {"failed", "queued"}
    ):
        raise ServiceError(409, "Job cannot be retried")
    try:
        enqueue_job(
            {
                "job_id": str(job.id),
                "chatbot_id": str(chatbot_id),
                "file_id": str(file.id),
                "s3_key": file.s3_key,
                "file_extension": file.file_extension,
            }
        )
    except Exception as exc:
        raise ServiceError(503, "Ingestion queue unavailable") from exc
    job.status = "queued"
    job.error_message = None
    job.retry_count = 0
    session.add(job)
    session.commit()
    return {"job_id": str(job.id), "status": "queued"}


def delete_document(session: Session, chatbot_id: uuid.UUID, file_id: uuid.UUID) -> dict:
    require_chatbot(session, chatbot_id)
    record = get_file(session, file_id)
    if not record or record.chatbot_id != chatbot_id or record.deleted_at is not None:
        raise ServiceError(404, "Document not found")
    soft_delete_chatbot_file(session, chatbot_id=chatbot_id, file_id=file_id)
    return {"file_id": str(file_id), "status": "deleted"}
