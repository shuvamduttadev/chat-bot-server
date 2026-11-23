import os
from dotenv import load_dotenv

load_dotenv()


def env_int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
AWS_S3_BUCKET = os.getenv("AWS_S3_BUCKET", "")
AWS_SQS_QUEUE_URL = os.getenv("AWS_SQS_INGESTION_QUEUE_URL") or os.getenv("AWS_SQS_QUEUE_URL", "")
AWS_DYNAMODB_TABLE = os.getenv("AWS_DYNAMODB_TABLE", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")
BEDROCK_EMBEDDING_MODEL_ID = os.getenv("BEDROCK_EMBEDDING_MODEL_ID") or os.getenv("EMBEDDING_MODEL", "")
BEDROCK_GRAPH_EXTRACTION_MODEL_ID = os.getenv("BEDROCK_GRAPH_EXTRACTION_MODEL_ID", "")
OPENSEARCH_ENDPOINT = os.getenv("OPENSEARCH_ENDPOINT", "")
OPENSEARCH_INDEX_NAME = os.getenv("OPENSEARCH_INDEX_NAME") or os.getenv("OPENSEARCH_INDEX", "chatbot-documents")
NEPTUNE_ENDPOINT = os.getenv("NEPTUNE_ENDPOINT", "")
NEPTUNE_QUERY_LANGUAGE = os.getenv("NEPTUNE_QUERY_LANGUAGE", "opencypher")
MAX_DOCUMENT_SIZE_MB = env_int("MAX_DOCUMENT_SIZE_MB", 20)
CHUNK_SIZE_TOKENS = env_int("CHUNK_SIZE_TOKENS", 600)
CHUNK_OVERLAP_TOKENS = env_int("CHUNK_OVERLAP_TOKENS", 75)
WORKER_CONCURRENCY = env_int("WORKER_CONCURRENCY", 2)
SQS_VISIBILITY_TIMEOUT = env_int("SQS_VISIBILITY_TIMEOUT", 900)
SQS_MAX_RECEIVE_COUNT = env_int("SQS_MAX_RECEIVE_COUNT", 5)
