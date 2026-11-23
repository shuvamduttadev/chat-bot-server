from __future__ import annotations

import hashlib
import json
import signal
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import ClientError
from langchain_aws import BedrockEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import text

from app import config
from app.postgres import sessions


ALLOWED_EXTENSIONS = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".txt": "text/plain", ".html": "text/html"}
shutdown_requested = False


def _stop_worker(signum, frame):
    global shutdown_requested
    shutdown_requested = True


def parse_s3_event(body: str) -> tuple[str, str, str | None]:
    event = json.loads(body)
    record = event["Records"][0]
    if record.get("eventName", "").startswith("ObjectCreated"):
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]
        version_id = record["s3"]["object"].get("versionId")
        return bucket, key, version_id
    raise ValueError("Unsupported S3 event")


def resolve_version(connection, bucket: str, key: str):
    row = connection.execute(
        text("""
            SELECT dv.id, dv.document_id, dv.version_number, dv.status, dv.s3_bucket, dv.s3_key,
                   d.organization_id, d.agent_id, d.knowledge_base_id, d.filename, d.content_type, d.file_size,
                   kb.graph_enabled
            FROM document_versions dv
            JOIN documents d ON d.id = dv.document_id
            JOIN knowledge_bases kb ON kb.id = d.knowledge_base_id
            WHERE dv.s3_bucket = :bucket AND dv.s3_key = :key
        """),
        {"bucket": bucket, "key": key},
    ).mappings().first()
    if row is None:
        raise LookupError("Document version not found")
    if row["status"] == "indexed":
        return row
    return row


def detect_format(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported document extension")
    header = path.read_bytes()[:8]
    if suffix == ".pdf" and header != b"%PDF":
        raise ValueError("Invalid PDF file")
    return suffix


def load_text(path: Path, suffix: str) -> list[dict[str, Any]]:
    if suffix == ".txt":
        return [{"text": path.read_text(encoding="utf-8", errors="replace"), "page": 1, "section": None}]
    if suffix == ".html":
        try:
            from bs4 import BeautifulSoup
        except ImportError as exc:
            raise RuntimeError("BeautifulSoup is required for HTML parsing") from exc
        text_value = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser").get_text("\n")
        return [{"text": text_value, "page": 1, "section": None}]
    if suffix == ".pdf":
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError("PyMuPDF is required for PDF parsing") from exc
        pages = fitz.open(path)
        return [{"text": page.get_text("text"), "page": index + 1, "section": None} for index, page in enumerate(pages)]
    if suffix == ".docx":
        try:
            import docx
        except ImportError as exc:
            raise RuntimeError("python-docx is required for DOCX parsing") from exc
        document = docx.Document(str(path))
        return [{"text": "\n".join(paragraph.text for paragraph in document.paragraphs), "page": 1, "section": None}]
    raise ValueError("Unsupported document format")


def chunk_pages(pages: list[dict[str, Any]], row) -> list[dict[str, Any]]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE_TOKENS * 4,
        chunk_overlap=config.CHUNK_OVERLAP_TOKENS * 4,
    )
    chunks = []
    for page in pages:
        for text_value in splitter.split_text(page["text"]):
            if text_value.strip():
                index = len(chunks)
                chunk_id = str(uuid.uuid5(uuid.UUID(str(row["id"])), str(index)))
                chunks.append({
                    "chunk_id": chunk_id,
                    "tenant_id": str(row["organization_id"]),
                    "agent_id": str(row["agent_id"]),
                    "knowledge_base_id": str(row["knowledge_base_id"]),
                    "document_id": str(row["document_id"]),
                    "document_version_id": str(row["id"]),
                    "chunk_index": index,
                    "content": text_value,
                    "page": page["page"],
                    "section": page["section"],
                    "filename": row["filename"],
                })
    if not chunks:
        raise ValueError("Document has no extractable text")
    return chunks


def embed_chunks(chunks: list[dict[str, Any]]) -> list[list[float]]:
    if not config.BEDROCK_EMBEDDING_MODEL_ID:
        raise RuntimeError("BEDROCK_EMBEDDING_MODEL_ID is not configured")
    embeddings = BedrockEmbeddings(model_id=config.BEDROCK_EMBEDDING_MODEL_ID, region_name=config.AWS_REGION)
    vectors = []
    for attempt in range(5):
        try:
            for offset in range(0, len(chunks), 32):
                vectors.extend(embeddings.embed_documents([chunk["content"] for chunk in chunks[offset:offset + 32]]))
            if len(vectors) != len(chunks):
                raise RuntimeError("Embedding count does not match chunk count")
            if vectors and len({len(vector) for vector in vectors}) != 1:
                raise RuntimeError("Embedding dimensions are inconsistent")
            return vectors
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code not in {"ThrottlingException", "TooManyRequestsException", "ServiceUnavailableException"}:
                raise
            time.sleep(min(30, 2 ** attempt))
    raise RuntimeError("Bedrock throttling retry limit exceeded")


def opensearch_upsert(chunks: list[dict[str, Any]], vectors: list[list[float]]) -> None:
    if not config.OPENSEARCH_ENDPOINT:
        raise RuntimeError("OPENSEARCH_ENDPOINT is not configured")
    import json
    from urllib.parse import urlparse
    import boto3
    from opensearchpy import AWSV4SignerAuth, OpenSearch, RequestsHttpConnection

    parsed = urlparse(config.OPENSEARCH_ENDPOINT)
    credentials = boto3.Session().get_credentials()
    if credentials is None:
        raise RuntimeError("AWS credentials are required for OpenSearch")
    client = OpenSearch(
        hosts=[{"host": parsed.hostname, "port": 443}],
        http_auth=AWSV4SignerAuth(credentials, config.AWS_REGION, "aoss"),
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        timeout=30,
    )
    dimension = len(vectors[0])
    if not client.indices.exists(index=config.OPENSEARCH_INDEX_NAME):
        client.indices.create(index=config.OPENSEARCH_INDEX_NAME, body={
            "settings": {"index.knn": True},
            "mappings": {"properties": {
                "vector": {"type": "knn_vector", "dimension": dimension, "method": {"name": "hnsw", "engine": "faiss", "space_type": "cosinesimil"}},
                "tenant_id": {"type": "keyword"}, "agent_id": {"type": "keyword"},
                "knowledge_base_id": {"type": "keyword"}, "document_id": {"type": "keyword"},
                "document_version_id": {"type": "keyword"},
            }},
        })
    lines = []
    for chunk, vector in zip(chunks, vectors):
        lines.append(json.dumps({"index": {"_index": config.OPENSEARCH_INDEX_NAME, "_id": chunk["chunk_id"]}}))
        lines.append(json.dumps({**chunk, "vector": vector, "created_at": datetime.now(timezone.utc).isoformat()}))
    response = client.bulk(body="\n".join(lines) + "\n", refresh="wait_for")
    if response.get("errors"):
        raise RuntimeError("OpenSearch rejected one or more chunks")
