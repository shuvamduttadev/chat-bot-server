"""Document lifecycle and SQS handoff for the internal AI API."""

import hashlib
import uuid
from pathlib import Path
from typing import BinaryIO

from app.core.config import EMBEDDING_MODEL, MAX_FILE_MB
from app.services import dynamodb as db
from app.services.errors import ServiceError
from app.services.ingestion.queue import enqueue_job
from app.services.ingestion.repository import (
    create_chatbot_file,
    create_ingestion_job,
    get_file,
    get_job,
    list_chatbot_files,
    set_job_status,
    soft_delete_chatbot_file,
)
from app.services.ingestion.storage import delete_object, upload_fileobj
from app.services.vectordb.vector_store import delete_file_points

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}


def require_chatbot(chatbot_id: uuid.UUID) -> dict:
    chatbot = db.chatbot(chatbot_id)
    if not chatbot:
        raise ServiceError(404, "Chatbot not found")
    return chatbot


def upload_document(chatbot_id: uuid.UUID, *, fileobj: BinaryIO,
                    filename: str, content_type: str | None) -> dict:
    require_chatbot(chatbot_id)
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
        url = upload_fileobj(fileobj=fileobj, key=key,
                             content_type=content_type or "application/octet-stream")
        record = create_chatbot_file(
            chatbot_id, id=str(file_id), file_name=f"{file_id}.{extension}",
            original_file_name=name, s3_key=key, s3_url=url,
            mime_type=content_type or "application/octet-stream",
            file_extension=extension, file_size=size, content_hash=digest.hexdigest(),
            embedding_model=EMBEDDING_MODEL or "",
        )
        job = create_ingestion_job(chatbot_id, file_id)
        enqueue_job({"job_id": job["id"], "chatbot_id": str(chatbot_id),
                     "file_id": record["id"], "s3_key": key, "file_extension": extension})
    except Exception as exc:
        if "job" in locals():
            set_job_status(chatbot_id, uuid.UUID(job["id"]), "failed",
                           error_message="Unable to enqueue document")
        raise ServiceError(503, "Document ingestion unavailable") from exc
    return {"file_id": record["id"], "job_id": job["id"], "status": "queued"}


def list_documents(chatbot_id: uuid.UUID) -> list[dict]:
    require_chatbot(chatbot_id)
    return [{"file_id": file["id"], "name": file["original_file_name"],
             "status": file["status"], "chunks": file.get("total_chunks"),
             "error": file.get("processing_error")}
            for file in list_chatbot_files(chatbot_id)]


def job_status(chatbot_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    require_chatbot(chatbot_id)
    job = get_job(chatbot_id, job_id)
    if not job:
        raise ServiceError(404, "Job not found")
    return {"job_id": job["id"], "status": job["status"],
            "retry_count": job.get("retry_count", 0)}


def retry_job(chatbot_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    require_chatbot(chatbot_id)
    job = get_job(chatbot_id, job_id)
    if not job:
        raise ServiceError(404, "Job not found")
    file = get_file(chatbot_id, uuid.UUID(job["file_id"]))
    if not file or file.get("deleted_at") or job["status"] not in {"failed", "queued"}:
        raise ServiceError(409, "Job cannot be retried")
    try:
        enqueue_job({"job_id": job["id"], "chatbot_id": str(chatbot_id),
                     "file_id": file["id"], "s3_key": file["s3_key"],
                     "file_extension": file["file_extension"]})
    except Exception as exc:
        raise ServiceError(503, "Ingestion queue unavailable") from exc
    set_job_status(chatbot_id, job_id, "queued", error_message="", retry_count=0)
    return {"job_id": job["id"], "status": "queued"}


def delete_document(chatbot_id: uuid.UUID, file_id: uuid.UUID) -> dict:
    require_chatbot(chatbot_id)
    record = get_file(chatbot_id, file_id)
    if not record or record.get("deleted_at"):
        raise ServiceError(404, "Document not found")
    soft_delete_chatbot_file(chatbot_id, file_id)
    delete_file_points(str(chatbot_id), str(file_id))
    delete_object(key=record["s3_key"])
    return {"file_id": str(file_id), "status": "deleted"}
