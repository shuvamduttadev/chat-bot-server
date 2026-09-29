import hashlib
import uuid
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user_id
from app.core.config import EMBEDDING_MODEL, MAX_FILE_MB
from app.db.session import get_session
from app.schemas.api_response_types import APIResponse
from app.schemas.chatbot_file_types import ChatbotFileResponse
from app.services.chatbot_file_services import (
    create_chatbot_file,
    create_ingestion_job,
    get_file,
    list_chatbot_files,
    soft_delete_chatbot_file,
)
from app.services.chatbot_services import get_chatbot_by_id
from app.services.redis_queue import enqueue_job
from app.services.s3_service import create_download_url, upload_fileobj

router = APIRouter(prefix="/chatbot/files", tags=["File"])

ALLOWED_EXTS = {"pdf", "doc", "docx", "txt"}


def _ensure_chatbot(session: Session, chatbot_id: uuid.UUID, user_id: uuid.UUID):
    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chatbot not found.")
    return chatbot


def _safe_filename(name: str) -> str:
    name = (name or "").strip().replace("\\", "_").replace("/", "_")
    return name or "file"


def _hash_and_size(upload: UploadFile) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    while True:
        chunk = upload.file.read(1024 * 1024)
        if not chunk:
            break
        h.update(chunk)
        size += len(chunk)
        if size > MAX_FILE_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"File exceeds {MAX_FILE_MB} MB limit.")
    upload.file.seek(0)
    return h.hexdigest(), size


@router.post(
    "/upload",
    response_model=APIResponse[dict],
    response_model_exclude_none=True,
)
def upload_files(
    chatbot_id: uuid.UUID = Form(...),
    files: list[UploadFile] = File(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)

    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required.")

    created: list[dict] = []

    for upload in files:
        original = _safe_filename(upload.filename or "")
        ext = Path(original).suffix.lower().lstrip(".")
        if ext not in ALLOWED_EXTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type: .{ext}. Allowed: pdf, doc, docx, txt",
            )

        content_hash, file_size = _hash_and_size(upload)
        file_id = uuid.uuid4()
        stored_name = f"{file_id}.{ext}"
        s3_key = f"chatbots/{chatbot_id}/files/{stored_name}"
        mime_type = upload.content_type or "application/octet-stream"

        try:
            s3_url = upload_fileobj(fileobj=upload.file, key=s3_key, content_type=mime_type)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail="S3 storage is not configured.") from exc
        except (BotoCoreError, ClientError) as exc:
            raise HTTPException(status_code=502, detail="Unable to upload file to S3.") from exc

        record = create_chatbot_file(
            session,
            chatbot_id=chatbot_id,
            file_name=stored_name,
            original_file_name=original,
            s3_key=s3_key,
            s3_url=s3_url,
            mime_type=mime_type,
            file_extension=ext,
            file_size=file_size,
            content_hash=content_hash,
            embedding_model=EMBEDDING_MODEL or None,
        )

        job = create_ingestion_job(session, chatbot_id=chatbot_id, file_id=record.id)

        enqueue_job(
            {
                "job_id": str(job.id),
                "chatbot_id": str(chatbot_id),
                "file_id": str(record.id),
                "s3_key": s3_key,
                "file_extension": ext,
            }
        )

        created.append(
            {
                "file_id": str(record.id),
                "job_id": str(job.id),
                "original_file_name": record.original_file_name,
                "s3_url": record.s3_url,
                "status": record.status,
            }
        )

    return APIResponse(success=True, data={"files": created})


@router.get("/{chatbot_id}/{file_id}/download", response_model=APIResponse[dict])
def download_file(
    chatbot_id: uuid.UUID,
    file_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    record = get_file(session, file_id)
    if not record or record.chatbot_id != chatbot_id or record.deleted_at is not None:
        raise HTTPException(status_code=404, detail="File not found.")
    try:
        url = create_download_url(key=record.s3_key)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="S3 storage is not configured.") from exc
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(status_code=502, detail="Unable to create S3 download link.") from exc
    return APIResponse(success=True, data={"url": url, "expires_in": 300})


@router.get(
    "/{chatbot_id}",
    response_model=APIResponse[list[ChatbotFileResponse]],
    response_model_exclude_none=True,
)
def get_files(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    files = list_chatbot_files(session, chatbot_id=chatbot_id)
    return APIResponse(
        success=True,
        message="Files retrieved successfully",
        data=[ChatbotFileResponse.model_validate(f) for f in files],
    )


@router.delete(
    "/{chatbot_id}/{file_id}",
    response_model=APIResponse[ChatbotFileResponse],
    response_model_exclude_none=True,
)
def delete_file(
    chatbot_id: uuid.UUID,
    file_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    deleted = soft_delete_chatbot_file(session, chatbot_id=chatbot_id, file_id=file_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")

    return APIResponse(
        success=True,
        message="File deleted successfully",
        data=ChatbotFileResponse.model_validate(deleted),
    )
