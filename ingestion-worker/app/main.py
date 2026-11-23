from __future__ import annotations

import json
import signal
import socket
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import boto3
from sqlalchemy import text

from app import config
from app.document_processor import (
    chunk_pages,
    detect_format,
    embed_chunks,
    load_text,
    opensearch_upsert,
    parse_s3_event,
    resolve_version,
)
from app.dynamodb import claim_lease, put_state
from app.graph import extract_graph, neptune_upsert


worker_id = f"{socket.gethostname()}:{uuid.uuid4()}"
stopping = False


def stop(signum, frame):
    global stopping
    stopping = True


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)


def process_message(message: dict) -> None:
    bucket, key, version_id = parse_s3_event(message["Body"])
    if bucket != config.AWS_S3_BUCKET:
        raise ValueError("S3 event bucket is not approved")

    from app.postgres import sessions

    session = sessions()()
    try:
        row = resolve_version(session.get_bind().connect(), bucket, key)
        row_id = str(row["id"])
        document_id = str(row["document_id"])
        job_id = str(uuid.uuid4())
        if not claim_lease(document_id, row_id, worker_id, job_id):
            return
        if row["status"] == "indexed":
            return

        s3 = boto3.client("s3", region_name=config.AWS_REGION)
        head = s3.head_object(Bucket=bucket, Key=key, **({"VersionId": version_id} if version_id else {}))
        if int(head["ContentLength"]) > config.MAX_DOCUMENT_SIZE_MB * 1024 * 1024:
            raise ValueError("Document exceeds maximum size")

        session.execute(text("UPDATE document_versions SET status = 'processing', error_message = NULL WHERE id = :id"), {"id": row_id})
        session.execute(text("UPDATE documents SET status = 'processing' WHERE id = :id"), {"id": document_id})
        session.commit()

        with tempfile.TemporaryDirectory(prefix="rag_ingest_") as directory:
            path = Path(directory) / ("source" + Path(key).suffix.lower())
            s3.download_file(bucket, key, str(path), **({"ExtraArgs": {"VersionId": version_id}} if version_id else {}))
            suffix = detect_format(path)
            digest = hashlib_sha256(path)
            session.execute(text("UPDATE document_versions SET checksum_sha256 = :checksum WHERE id = :id"), {"checksum": digest, "id": row_id})
            session.commit()
            pages = load_text(path, suffix)
            chunks = chunk_pages(pages, row)
            vectors = embed_chunks(chunks)
            opensearch_upsert(chunks, vectors)

        graph_run_id = str(uuid.uuid4())
        if row["graph_enabled"]:
            graph = extract_graph(chunks, row)
            neptune_upsert(graph, row)
            put_state(f"DOC#{document_id}#VER#{row_id}", "GRAPH", {"status": "completed", "stage": "graph"})
        else:
            put_state(f"DOC#{document_id}#VER#{row_id}", "GRAPH", {"status": "disabled", "stage": "graph"})

        session.execute(
            text("""
                UPDATE document_versions
                SET status = 'indexed', indexed_at = :now, total_pages = :pages,
                    total_chunks = :chunks, embedding_model = :model, chunking_version = 'v1'
                WHERE id = :id
            """),
            {"now": datetime.now(timezone.utc), "pages": len(pages), "chunks": len(chunks),
             "model": config.BEDROCK_EMBEDDING_MODEL_ID, "id": row_id},
        )
        session.execute(
            text("""
                UPDATE documents SET status = 'indexed', active_version_id = :version_id, updated_at = :now
                WHERE id = :id
            """),
            {"version_id": row_id, "now": datetime.now(timezone.utc), "id": document_id},
        )
        session.execute(
            text("""
                UPDATE document_versions SET status = 'superseded'
                WHERE document_id = :document_id AND id <> :version_id
                  AND status = 'indexed'
            """),
            {"document_id": document_id, "version_id": row_id},
        )
        session.execute(text("UPDATE ingestion_jobs SET status = 'completed', current_stage = 'completed', completed_at = :now WHERE document_version_id = :id"), {"now": datetime.now(timezone.utc), "id": row_id})
        session.commit()
        put_state(f"JOB#{job_id}", "STATUS", {"status": "completed", "tenant_id": str(row["organization_id"]), "document_id": document_id, "document_version_id": row_id})
    except Exception as exc:
        session.rollback()
        session.execute(text("UPDATE document_versions SET status = 'failed', error_message = :error WHERE s3_bucket = :bucket AND s3_key = :key"), {"error": str(exc)[:2000], "bucket": bucket, "key": key})
        session.execute(text("UPDATE ingestion_jobs SET status = 'failed', error_code = 'PROCESSING_ERROR', error_message = :error, updated_at = :now WHERE document_version_id = (SELECT id FROM document_versions WHERE s3_bucket = :bucket AND s3_key = :key)"), {"error": str(exc)[:2000], "now": datetime.now(timezone.utc), "bucket": bucket, "key": key})
        session.commit()
        raise
    finally:
        session.close()


def hashlib_sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run() -> None:
    print(config.AWS_SQS_QUEUE_URL)
    if not config.AWS_SQS_QUEUE_URL:
        raise RuntimeError("AWS_SQS_INGESTION_QUEUE_URL is not configured")
    sqs = boto3.client("sqs", region_name=config.AWS_REGION)
    while not stopping:
        response = sqs.receive_message(
            QueueUrl=config.AWS_SQS_QUEUE_URL,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
            VisibilityTimeout=config.SQS_VISIBILITY_TIMEOUT,
        )
        for message in response.get("Messages", []):
            try:
                process_message(message)
            except Exception:
                continue
            else:
                sqs.delete_message(QueueUrl=config.AWS_SQS_QUEUE_URL, ReceiptHandle=message["ReceiptHandle"])


if __name__ == "__main__":
    run()
