import re
import uuid
from pathlib import Path

import boto3
from botocore.config import Config
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import (
    AWS_S3_BUCKET,
    AWS_S3_BUCKET_REGION,
    MAX_DOCUMENT_SIZE_MB,
    SQS_MAX_RECEIVE_COUNT,
)
from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.chatbot import Chatbot
from app.models.document import Document, DocumentVersion
from app.models.ingestion_job import IngestionJob
from app.models.knowledge_base import KnowledgeBase
from app.models.organization_member import OrganizationMember
from app.models.user import User


router = APIRouter(prefix="/bots", tags=["documents"])

PRESIGN_EXPIRES_SECONDS = 900
ALLOWED_TYPES = {
    ".pdf": {"application/pdf"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    ".txt": {"text/plain"},
    ".md": {"text/markdown", "text/plain"},
    ".html": {"text/html", "application/xhtml+xml"},
    ".csv": {"text/csv"},
}


class UploadUrlRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=500)
    content_type: str | None = Field(default=None, max_length=150)
    size_bytes: int | None = Field(default=None, gt=0)
    file_size: int | None = Field(default=None, gt=0)


class UploadUrlResponse(BaseModel):
    doc_id: str
    document_id: str
    document_version_id: str
    upload_url: str
    fields: dict[str, str]
    object_key: str
    expires_in: int
    max_size_bytes: int
    status: str


def sanitize_filename(name: str) -> str:
    name = Path(name.replace("\\", "/")).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")
    return name or "document"


@router.post("/{bot_id}/documents/upload-url", response_model=UploadUrlResponse)
async def create_upload_url(
    bot_id: uuid.UUID,
    body: UploadUrlRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UploadUrlResponse:
    bot = await db.get(Chatbot, bot_id)
    if bot is None or bot.status != "active":
        raise HTTPException(
            status_code=404,
            detail={"code": "BOT_NOT_FOUND", "message": "Bot not found"},
        )

    result = await db.execute(
        select(KnowledgeBase).where(
            KnowledgeBase.agent_id == bot.id,
            KnowledgeBase.status == "active",
        )
    )
    knowledge_bases = list(result.scalars().all())
    if not knowledge_bases:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "KNOWLEDGE_BASE_NOT_FOUND",
                "message": "No active knowledge base exists for this bot",
            },
        )
    if len(knowledge_bases) > 1:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "MULTIPLE_KNOWLEDGE_BASES",
                "message": "Specify a knowledge base before uploading",
            },
        )

    knowledge_base = knowledge_bases[0]
    membership_result = await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == knowledge_base.organization_id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.status == "active",
        )
    )
    membership = membership_result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "ORGANIZATION_NOT_FOUND",
                "message": "Organization membership not found",
            },
        )
    if membership.role not in {"owner", "admin"} and bot.user_id != user.id:
        raise HTTPException(
            status_code=403,
            detail={"code": "FORBIDDEN", "message": "Upload permission required"},
        )

    filename = sanitize_filename(body.filename)
    extension = Path(filename).suffix.lower()
    allowed_content_types = ALLOWED_TYPES.get(extension)
    if allowed_content_types is None:
        raise HTTPException(
            status_code=415,
            detail={
                "code": "UNSUPPORTED_FILE_TYPE",
                "message": "Unsupported document type",
            },
        )

    content_type = (body.content_type or next(iter(allowed_content_types))).lower()
    if content_type not in allowed_content_types:
        raise HTTPException(
            status_code=415,
            detail={
                "code": "CONTENT_TYPE_MISMATCH",
                "message": "Filename and content type do not match",
            },
        )

    file_size = body.file_size if body.file_size is not None else body.size_bytes
    if file_size is None:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "file_size or size_bytes is required",
            },
        )

    max_size_bytes = MAX_DOCUMENT_SIZE_MB * 1024 * 1024
    if file_size > max_size_bytes:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "FILE_TOO_LARGE",
                "message": f"Document exceeds {MAX_DOCUMENT_SIZE_MB} MB",
            },
        )
    if not AWS_S3_BUCKET:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "UPLOAD_UNAVAILABLE",
                "message": "S3 upload storage is not configured",
            },
        )

    document_id = uuid.uuid4()
    version_id = uuid.uuid4()
    object_key = (
        f"organizations/{knowledge_base.organization_id}/agents/{knowledge_base.agent_id}"
        f"/knowledge-bases/{knowledge_base.id}/documents/{document_id}"
        f"/versions/{version_id}/source/{filename}"
    )

    document = Document(
        id=document_id,
        organization_id=knowledge_base.organization_id,
        agent_id=knowledge_base.agent_id,
        knowledge_base_id=knowledge_base.id,
        uploaded_by=user.id,
        filename=filename,
        content_type=content_type,
        file_size=file_size,
        status="pending_upload",
    )
    version = DocumentVersion(
        id=version_id,
        document_id=document_id,
        version_number=1,
        s3_bucket=AWS_S3_BUCKET,
        s3_key=object_key,
        status="pending_upload",
    )
    job = IngestionJob(
        organization_id=knowledge_base.organization_id,
        document_id=document_id,
        document_version_id=version_id,
        job_type="document_ingestion",
        status="queued",
        attempt_count=0,
        max_attempts=SQS_MAX_RECEIVE_COUNT,
        idempotency_key=f"s3:{AWS_S3_BUCKET}:{object_key}",
    )

    db.add_all([document, version, job])
    try:
        await db.flush()
        client = boto3.client(
            "s3",
            region_name=AWS_S3_BUCKET_REGION,
            config=Config(signature_version="s3v4"),
        )
        presigned = client.generate_presigned_post(
            Bucket=AWS_S3_BUCKET,
            Key=object_key,
            Fields={"Content-Type": content_type},
            Conditions=[
                {"bucket": AWS_S3_BUCKET},
                {"key": object_key},
                {"Content-Type": content_type},
                ["content-length-range", 1, max_size_bytes],
            ],
            ExpiresIn=PRESIGN_EXPIRES_SECONDS,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(
            status_code=503,
            detail={
                "code": "UPLOAD_CREATION_FAILED",
                "message": "Unable to create document upload",
            },
        )

    document_id_text = str(document_id)
    return UploadUrlResponse(
        doc_id=document_id_text,
        document_id=document_id_text,
        document_version_id=str(version_id),
        upload_url=presigned["url"],
        fields=presigned["fields"],
        object_key=object_key,
        expires_in=PRESIGN_EXPIRES_SECONDS,
        max_size_bytes=max_size_bytes,
        status="pending_upload",
    )
