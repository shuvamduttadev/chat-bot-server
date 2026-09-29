from __future__ import annotations

import os
from pathlib import Path

SERVER_ROOT = Path(__file__).resolve().parents[2]
DOTENV_PATH = SERVER_ROOT / ".env"

if DOTENV_PATH.exists():
    from dotenv import load_dotenv

    load_dotenv(dotenv_path=DOTENV_PATH)

APP_NAME = "AI Support Agent"
API_VERSION = "3.0.0"

AWS_REGION = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
BEDROCK_REGION = os.getenv("BEDROCK_REGION", AWS_REGION)
BEDROCK_CHAT_MODEL_ID = os.getenv("BEDROCK_CHAT_MODEL_ID", "").strip()
BEDROCK_MAX_TOKENS = int(os.getenv("BEDROCK_MAX_TOKENS", "2048"))
BEDROCK_TEMPERATURE = float(os.getenv("BEDROCK_TEMPERATURE", "0.7"))
BEDROCK_READ_TIMEOUT = float(os.getenv("BEDROCK_READ_TIMEOUT", "120"))
AWS_SNS_TOPIC_ARN = os.getenv("AWS_SNS_TOPIC_ARN", "").strip()
AWS_SNS_REGION = os.getenv("AWS_SNS_REGION", AWS_REGION)
SNS_CHUNK_SIZE = max(1, min(int(os.getenv("SNS_CHUNK_SIZE", "512")), 8192))
AWS_S3_KMS_KEY_ID = os.getenv("AWS_S3_KMS_KEY_ID", "").strip()

SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful support agent. Answer concisely and helpfully. "
    "When the user shares files or images, analyse them and answer based on their content.",
)
CONTEXT_TURNS = int(os.getenv("CONTEXT_TURNS") or os.getenv("MAX_HISTORY") or "20")
MAX_FILE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
MAX_EXTRACT_CHARS = int(os.getenv("MAX_EXTRACT_CHARS", "12000"))

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-me-in-production")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
JWT_RESET_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_RESET_TOKEN_EXPIRE_MINUTES", "60"))

# Widget auth (frontend mounted widget -> backend register)
WIDGET_SECRET_KEY = os.getenv("WIDGET_SECRET_KEY", "change-me-in-production")
WIDGET_JWT_ALGORITHM = os.getenv("WIDGET_JWT_ALGORITHM", "HS256")
WIDGET_TOKEN_EXPIRE_DAYS = int(os.getenv("WIDGET_TOKEN_EXPIRE_DAYS", "30"))

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "no-reply@example.com")
FRONTEND_URL = os.getenv("FRONTEND_URL", "")

ALLOWED_EXTS = {
    "jpg",
    "jpeg",
    "png",
    "gif",
    "webp",
    "pdf",
    "txt",
    "csv",
    "doc",
    "docx",
    "xls",
    "xlsx",
}
IMAGE_EXTS = {
    "jpg",
    "jpeg",
    "png",
    "gif",
    "webp",
}
TEXT_EXTS = {
    "txt",
    "csv",
}

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")

# RAG / uploaded file knowledge system
REDIS_URL = os.getenv("REDIS_URL", "").strip()
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "").strip()
EMBEDDING_MODEL_REGION = (
    os.getenv("EMBEDDING_MODEL_REGION", BEDROCK_REGION).strip() or BEDROCK_REGION
)
EMBEDDING_CHUNK_SIZE = int(os.getenv("EMBEDDING_CHUNK_SIZE", "1000"))
EMBEDDING_CHUNK_OVERLAP = int(os.getenv("EMBEDDING_CHUNK_OVERLAP", "400"))
QDRANT_URL = os.getenv("QDRANT_URL", "").strip()
SEMANTIC_SEARCH_TOP_K = int(os.getenv("SEMANTIC_SEARCH_TOP_K", "5"))
AWS_S3_BUCKET = os.getenv("AWS_S3_BUCKET", "").strip()
AWS_S3_BUCKET_REGION = os.getenv("AWS_S3_BUCKET_REGION", AWS_REGION).strip() or AWS_REGION


def _parse_allowed_origins(value: str) -> list[str]:
    fragments = [part.strip() for part in value.split(",") if part.strip()]
    if not fragments:
        return ["*"]
    return fragments


ALLOWED_ORIGINS = _parse_allowed_origins(os.getenv("ALLOWED_ORIGINS", "*"))

UPLOAD_DIR = SERVER_ROOT / "uploads"
HISTORY_DIR = SERVER_ROOT / "history"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
HISTORY_DIR.mkdir(parents=True, exist_ok=True)
