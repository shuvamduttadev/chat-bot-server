import re
import uuid
from pathlib import Path

import boto3
from botocore.config import Config
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import (
    AWS_REGION,
    AWS_S3_BUCKET,
    AWS_S3_BUCKET_REGION,
    AWS_S3_KMS_KEY_ID,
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
from app.schemas.documents import DocumentUploadUrlRequest, DocumentUploadUrlResponse


router = APIRouter(prefix="/api/v1", tags=["documents"])
PRESIGNED_UPLOAD_EXPIRY_SECONDS = 900
ALLOWED_TYPES = {
    ".pdf": {"application/pdf"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    ".txt": {"text/plain"},
    ".html": {"text/html", "application/xhtml+xml"},
}


def _sanitize_filename(filename: str) -> str:
    name = Path(filename.replace("\\", "/")).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")
    return name or "document"


@router.post(
    "/knowledge-bases/{knowledge_base_id}/documents/upload-url",
    response_model=DocumentUploadUrlResponse,
)
async def create_document_upload_url(
    knowledge_base_id: uuid.UUID,
    body: DocumentUploadUrlRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentUploadUrlResponse:
    kb = await db.get(KnowledgeBase, knowledge_base_id)
    if kb is None or kb.status != "active":
        raise HTTPException(status_code=404, detail={"code": "KNOWLEDGE_BASE_NOT_FOUND", "message": "Knowledge base not found"})

    membership_result = await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == kb.organization_id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.status == "active",
        )
    )
    membership = membership_result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=404, detail={"code": "ORGANIZATION_NOT_FOUND", "message": "Organization membership not found"})
    if membership.role not in {"owner", "admin", "member"}:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "Upload permission required"})

    agent = await db.get(Chatbot, kb.agent_id)
    if agent is None or agent.status != "active":
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "User cannot upload to this knowledge base"})
    if membership.role not in {"owner", "admin"} and agent.user_id != user.id:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "Upload permission required"})

    filename = _sanitize_filename(body.filename)
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail={"code": "UNSUPPORTED_FILE_TYPE", "message": "Unsupported document type"})
    if body.content_type.lower() not in ALLOWED_TYPES[extension]:
        raise HTTPException(status_code=415, detail={"code": "CONTENT_TYPE_MISMATCH", "message": "Filename and content type do not match"})
    if body.file_size > MAX_DOCUMENT_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail={"code": "FILE_TOO_LARGE", "message": f"Document exceeds {MAX_DOCUMENT_SIZE_MB} MB"})
    if not AWS_S3_BUCKET:
        raise HTTPException(status_code=503, detail={"code": "UPLOAD_UNAVAILABLE", "message": "S3 upload storage is not configured"})

    document_id = uuid.uuid4()
    version_id = uuid.uuid4()
    object_key = (
        f"organizations/{kb.organization_id}/agents/{kb.agent_id}/knowledge-bases/{kb.id}"
        f"/documents/{document_id}/versions/{version_id}/source/{filename}"
    )

    document = Document(
        id=document_id,
        organization_id=kb.organization_id,
        agent_id=kb.agent_id,
        knowledge_base_id=kb.id,
        uploaded_by=user.id,
        filename=filename,
        content_type=body.content_type.lower(),
        file_size=body.file_size,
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
        organization_id=kb.organization_id,
        document_id=document_id,
        document_version_id=version_id,
        job_type="document_ingestion",
        status="queued",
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
        upload_url = client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": AWS_S3_BUCKET,
                "Key": object_key,
                "ContentType": body.content_type.lower(),
                "ServerSideEncryption": "AES256" if not AWS_S3_KMS_KEY_ID else "aws:kms",
                **({"SSEKMSKeyId": AWS_S3_KMS_KEY_ID} if AWS_S3_KMS_KEY_ID else {}),
            },
            ExpiresIn=PRESIGNED_UPLOAD_EXPIRY_SECONDS,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=503, detail={"code": "UPLOAD_CREATION_FAILED", "message": "Unable to create document upload"})

    return DocumentUploadUrlResponse(
        document_id=str(document_id),
        document_version_id=str(version_id),
        upload_url=upload_url,
        object_key=object_key,
        expires_in=PRESIGNED_UPLOAD_EXPIRY_SECONDS,
        status="pending_upload",
    )
