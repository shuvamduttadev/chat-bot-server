import os
import re
import uuid

import boto3
from botocore.config import Config
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/bots", tags=["documents"])

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
S3_BUCKET = "chatbot.shuvam.dev"
AWS_REGION = "ap-south-1"
PRESIGN_EXPIRES_SECONDS = 600  # 10 minutes
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB (tune per plan)

# extension -> allowed content type
ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".html": "text/html",
    ".csv": "text/csv",
}

# Module-level client: reused across requests.
# SigV4 is required for presigned POST in most regions.
s3_client = boto3.client(
    "s3",
    region_name=AWS_REGION,
    config=Config(signature_version="s3v4"),
)


# ---------------------------------------------------------------------------
# Auth / DB stubs: replace with your real implementations
# ---------------------------------------------------------------------------
class CurrentUser(BaseModel):
    id: str  # used as tenant_id


# async def get_current_user() -> CurrentUser:
#     """Replace with your JWT / session auth dependency."""
#     # raise NotImplementedError
#     pass


# async def get_bot_for_user(bot_id: str, user: CurrentUser):
#     """Return the bot only if it belongs to this user, else None."""
#     # raise NotImplementedError
#     pass


# async def create_document_record(
#     *, doc_id: str, tenant_id: str, bot_id: str, filename: str, s3_key: str
# ) -> None:
#     """Insert a documents row with status=UPLOADING."""
#     # raise NotImplementedError
#     pass


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class UploadUrlRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    size_bytes: int = Field(..., gt=0)


class UploadUrlResponse(BaseModel):
    doc_id: str
    upload_url: str
    fields: dict[str, str]  # must be sent as form fields BEFORE the file
    expires_in: int
    max_size_bytes: int


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def sanitize_filename(name: str) -> str:
    name = os.path.basename(name)
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------
@router.post("/{bot_id}/documents/upload-url", response_model=UploadUrlResponse)
async def create_upload_url(
    bot_id: str,
    body: UploadUrlRequest,
    # user: CurrentUser = Depends(get_current_user),
):
    # 1. The bot must belong to the logged-in user (prevents cross-tenant writes)
    # bot = await get_bot_for_user(bot_id, user)
    # if not bot:
    #     raise HTTPException(status_code=404, detail="Bot not found")

    # 2. Validate file type and size
    filename = sanitize_filename(body.filename)
    ext = os.path.splitext(filename)[1].lower()
    content_type = ALLOWED_TYPES.get(ext)
    if not content_type:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type. Allowed: {', '.join(ALLOWED_TYPES)}",
        )
    if body.size_bytes > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB",
        )

    # TODO: enforce plan limits here (file count, total storage) before issuing a URL

    # 3. Build a server-controlled S3 key. The client never chooses the path.
    doc_id = uuid.uuid4().hex
    s3_key = f"{bot_id}/{doc_id}/original{ext}"

    # 4. Record the document first so the S3 event handler can find it
    # await create_document_record(
    #     doc_id=doc_id,
    #     tenant_id=user.id,
    #     bot_id=bot_id,
    #     filename=filename,
    #     s3_key=s3_key,
    # )

    # 5. Presigned POST: S3 itself enforces size range and content type
    presigned = s3_client.generate_presigned_post(
        Bucket=S3_BUCKET,
        Key=s3_key,
        Fields={"Content-Type": content_type},
        Conditions=[
            {"Content-Type": content_type},
            ["content-length-range", 1, MAX_FILE_SIZE_BYTES],
        ],
        ExpiresIn=PRESIGN_EXPIRES_SECONDS,
    )

    return UploadUrlResponse(
        doc_id=doc_id,
        upload_url=presigned["url"],
        fields=presigned["fields"],
        expires_in=PRESIGN_EXPIRES_SECONDS,
        max_size_bytes=MAX_FILE_SIZE_BYTES,
    )


# {
#   "doc_id": "c4d7717cd9e94cd399a70d4ad2da9652",
#   "upload_url": "https://s3.ap-south-1.amazonaws.com/chatbot.shuvam.dev",
#   "fields": {
#     "Content-Type": "application/pdf",
#     "key": "test/c4d7717cd9e94cd399a70d4ad2da9652/original.pdf",
#     "x-amz-algorithm": "AWS4-HMAC-SHA256",
#     "x-amz-credential": "AKIAW3MECVA3YQQEONMA/20261120/ap-south-1/s3/aws4_request",
#     "x-amz-date": "20261120T081351Z",
#     "policy": "eyJleHBpcmF0aW9uIjogIjIwMjYtMTEtMjBUMDg6MjM6NTFaIiwgImNvbmRpdGlvbnMiOiBbeyJDb250ZW50LVR5cGUiOiAiYXBwbGljYXRpb24vcGRmIn0sIFsiY29udGVudC1sZW5ndGgtcmFuZ2UiLCAxLCAyNjIxNDQwMF0sIHsiYnVja2V0IjogImNoYXRib3Quc2h1dmFtLmRldiJ9LCB7ImtleSI6ICJ0ZXN0L2M0ZDc3MTdjZDllOTRjZDM5OWE3MGQ0YWQyZGE5NjUyL29yaWdpbmFsLnBkZiJ9LCB7IngtYW16LWFsZ29yaXRobSI6ICJBV1M0LUhNQUMtU0hBMjU2In0sIHsieC1hbXotY3JlZGVudGlhbCI6ICJBS0lBVzNNRUNWQTNZUVFFT05NQS8yMDI2MTEyMC9hcC1zb3V0aC0xL3MzL2F3czRfcmVxdWVzdCJ9LCB7IngtYW16LWRhdGUiOiAiMjAyNjExMjBUMDgxMzUxWiJ9XX0=",
#     "x-amz-signature": "c4fde6c57f95f0c4abdeec8412d851580fd975570205246f1905ee98b8af2772"
#   },
#   "expires_in": 600,
#   "max_size_bytes": 26214400
# }

#     curl -X POST "https://s3.ap-south-1.amazonaws.com/chatbot.shuvam.dev" ^
#   -F "key=test/c4d7717cd9e94cd399a70d4ad2da9652/original.pdf" ^
#   -F "Content-Type=application/pdf" ^
#   -F "x-amz-algorithm=AWS4-HMAC-SHA256" ^
#   -F "x-amz-credential=AKIAW3MECVA3YQQEONMA/20261120/ap-south-1/s3/aws4_request" ^
#   -F "x-amz-date=20261120T081351Z" ^
#   -F "policy=eyJleHBpcmF0aW9uIjogIjIwMjYtMTEtMjBUMDg6MjM6NTFaIiwgImNvbmRpdGlvbnMiOiBbeyJDb250ZW50LVR5cGUiOiAiYXBwbGljYXRpb24vcGRmIn0sIFsiY29udGVudC1sZW5ndGgtcmFuZ2UiLCAxLCAyNjIxNDQwMF0sIHsiYnVja2V0IjogImNoYXRib3Quc2h1dmFtLmRldiJ9LCB7ImtleSI6ICJ0ZXN0L2M0ZDc3MTdjZDllOTRjZDM5OWE3MGQ0YWQyZGE5NjUyL29yaWdpbmFsLnBkZiJ9LCB7IngtYW16LWFsZ29yaXRobSI6ICJBV1M0LUhNQUMtU0hBMjU2In0sIHsieC1hbXotY3JlZGVudGlhbCI6ICJBS0lBVzNNRUNWQTNZUVFFT05NQS8yMDI2MTEyMC9hcC1zb3V0aC0xL3MzL2F3czRfcmVxdWVzdCJ9LCB7IngtYW16LWRhdGUiOiAiMjAyNjExMjBUMDgxMzUxWiJ9XX0=" ^
#   -F "x-amz-signature=c4fde6c57f95f0c4abdeec8412d851580fd975570205246f1905ee98b8af2772" ^
#   -F "file=C:\Users\shuva\Downloads\Speed_Math_Foundation_IBPS_RRB.pdf"