import json
import os

from dotenv import load_dotenv

load_dotenv()


APP_NAME = "Chatbot"
API_VERSION = "1.0.0"

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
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
DYNAMODB_TABLE = os.getenv("DYNAMODB_TABLE", "").strip()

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
AWS_SQS_INGESTION_QUEUE_URL = os.getenv("AWS_SQS_INGESTION_QUEUE_URL", "").strip()
AWS_SQS_DLQ_URL = os.getenv("AWS_SQS_DLQ_URL", "").strip()
AWS_DYNAMODB_TABLE = os.getenv("AWS_DYNAMODB_TABLE", "RagOperationalState").strip()

BEDROCK_EMBEDDING_MODEL_ID = os.getenv("BEDROCK_EMBEDDING_MODEL_ID", EMBEDDING_MODEL).strip()
BEDROCK_GRAPH_EXTRACTION_MODEL_ID = os.getenv("BEDROCK_GRAPH_EXTRACTION_MODEL_ID", "").strip()
OPENSEARCH_INDEX_NAME = os.getenv("OPENSEARCH_INDEX_NAME", OPENSEARCH_INDEX).strip()
NEPTUNE_ENDPOINT = os.getenv("NEPTUNE_ENDPOINT", "").strip()
NEPTUNE_QUERY_LANGUAGE = os.getenv("NEPTUNE_QUERY_LANGUAGE", "opencypher").strip()
MAX_DOCUMENT_SIZE_MB = int(os.getenv("MAX_DOCUMENT_SIZE_MB", str(MAX_FILE_MB)))
CHUNK_SIZE_TOKENS = int(os.getenv("CHUNK_SIZE_TOKENS", "600"))
CHUNK_OVERLAP_TOKENS = int(os.getenv("CHUNK_OVERLAP_TOKENS", "75"))
WORKER_CONCURRENCY = max(1, int(os.getenv("WORKER_CONCURRENCY", "2")))
SQS_VISIBILITY_TIMEOUT = int(os.getenv("SQS_VISIBILITY_TIMEOUT", "900"))
SQS_MAX_RECEIVE_COUNT = int(os.getenv("SQS_MAX_RECEIVE_COUNT", "5"))


def _load_cors_origins() -> list[str]:
    origins = json.loads(os.getenv("WIDGET_CORS_ORIGINS", "[]"))
    if not isinstance(origins, list) or not all(isinstance(origin, str) for origin in origins):
        raise ValueError("WIDGET_CORS_ORIGINS must be a JSON array of strings")
    return origins


DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL must be set")

ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
WIDGET_JWT_SECRET = os.getenv("WIDGET_JWT_SECRET", "")
if len(WIDGET_JWT_SECRET) < 32:
    raise ValueError("WIDGET_JWT_SECRET must be at least 32 characters")

WIDGET_JWT_ALGORITHM = os.getenv("WIDGET_JWT_ALGORITHM", "HS256")
WIDGET_TOKEN_TTL_DAYS = int(os.getenv("WIDGET_TOKEN_TTL_DAYS", "30"))
ACCESS_JWT_SECRET = os.getenv("ACCESS_JWT_SECRET", WIDGET_JWT_SECRET)
if len(ACCESS_JWT_SECRET) < 32:
    raise ValueError("ACCESS_JWT_SECRET must be at least 32 characters")
ACCESS_JWT_ALGORITHM = os.getenv("ACCESS_JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_TTL_SECONDS = int(os.getenv("ACCESS_TOKEN_TTL_SECONDS", "900"))
ACCESS_JWT_ISSUER = os.getenv("ACCESS_JWT_ISSUER", "").strip() or None
ACCESS_JWT_AUDIENCE = os.getenv("ACCESS_JWT_AUDIENCE", "").strip() or None
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "console").lower()
SES_FROM_EMAIL = os.getenv("SES_FROM_EMAIL", "").strip()
SESSION_IDLE_TIMEOUT_MINUTES = int(os.getenv("SESSION_IDLE_TIMEOUT_MINUTES", "1440"))
MAX_HISTORY_MESSAGES = int(os.getenv("MAX_HISTORY_MESSAGES", "100"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() in {"true", "1", "yes", "on"}
WIDGET_CORS_ORIGINS = _load_cors_origins()
