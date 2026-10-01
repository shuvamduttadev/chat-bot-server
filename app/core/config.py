from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote_plus

SERVER_ROOT = Path(__file__).resolve().parents[2]
DOTENV_PATH = SERVER_ROOT / ".env"

if DOTENV_PATH.exists():
    from dotenv import load_dotenv

    load_dotenv(dotenv_path=DOTENV_PATH)

APP_NAME = "AI Support Agent"
API_VERSION = "3.0.0"

AWS_REGION = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "ap-south-1"
BEDROCK_REGION = os.getenv("BEDROCK_REGION", AWS_REGION)
BEDROCK_CHAT_MODEL_ID = os.getenv("BEDROCK_CHAT_MODEL_ID", "").strip()
BEDROCK_MAX_TOKENS = int(os.getenv("BEDROCK_MAX_TOKENS", "2048"))
BEDROCK_TEMPERATURE = float(os.getenv("BEDROCK_TEMPERATURE", "0.7"))
BEDROCK_READ_TIMEOUT = float(os.getenv("BEDROCK_READ_TIMEOUT", "120"))
AWS_S3_KMS_KEY_ID = os.getenv("AWS_S3_KMS_KEY_ID", "").strip()

SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful support agent. Answer concisely and helpfully. "
    "When the user shares files or images, analyse them and answer based on their content.",
)
MAX_FILE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL and os.getenv("DB_HOST"):
    db_user = quote_plus(os.getenv("DB_USER", "ai_app"))
    db_password = quote_plus(os.environ["DB_PASSWORD"])
    db_host = os.environ["DB_HOST"]
    db_name = os.getenv("DB_NAME", "ai_chat")
    DATABASE_URL = f"postgresql://{db_user}:{db_password}@{db_host}:5432/{db_name}"
DATABASE_URL = DATABASE_URL or "sqlite:///./app.db"

# RAG / uploaded file knowledge system
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "").strip()
EMBEDDING_MODEL_REGION = (
    os.getenv("EMBEDDING_MODEL_REGION", BEDROCK_REGION).strip() or BEDROCK_REGION
)
EMBEDDING_CHUNK_SIZE = int(os.getenv("EMBEDDING_CHUNK_SIZE", "1000"))
EMBEDDING_CHUNK_OVERLAP = int(os.getenv("EMBEDDING_CHUNK_OVERLAP", "400"))
MAX_DOCUMENT_CHUNKS = int(os.getenv("MAX_DOCUMENT_CHUNKS", "500"))
OPENSEARCH_ENDPOINT = os.getenv("OPENSEARCH_ENDPOINT", "").strip()
OPENSEARCH_INDEX = os.getenv("OPENSEARCH_INDEX", "chatbot-documents").strip()
AI_SERVICE_TOKEN = os.getenv("AI_SERVICE_TOKEN", "").strip()
MCP_SERVERS_JSON = os.getenv("MCP_SERVERS_JSON", "{}").strip()
AGENT_MAX_STEPS = max(2, min(int(os.getenv("AGENT_MAX_STEPS", "8")), 16))
CHAT_TIMEOUT_SECONDS = int(os.getenv("CHAT_TIMEOUT_SECONDS", "180"))
RAG_MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.3"))
RAG_MAX_CONTEXT_CHARS = int(os.getenv("RAG_MAX_CONTEXT_CHARS", "12000"))
AWS_SQS_QUEUE_URL = os.getenv("AWS_SQS_QUEUE_URL", "").strip()
SEMANTIC_SEARCH_TOP_K = int(os.getenv("SEMANTIC_SEARCH_TOP_K", "5"))
AWS_S3_BUCKET = os.getenv("AWS_S3_BUCKET", "").strip()
AWS_S3_BUCKET_REGION = os.getenv("AWS_S3_BUCKET_REGION", AWS_REGION).strip() or AWS_REGION
