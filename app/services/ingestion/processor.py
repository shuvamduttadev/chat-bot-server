from __future__ import annotations

import os
import socket
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.logger import logger
from app.services.chunking.chunker import split_documents
from app.services.embeddings.embedder import get_embeddings
from app.services.ingestion.loader import load_documents, page_count
from app.services.ingestion.queue import ack_job, requeue_job, reserve_job
from app.services.ingestion.repository import (
    add_chunk,
    get_file,
    get_job,
    set_file_status,
    set_job_status,
)
from app.services.ingestion.storage import download_to_path
from app.services.vectordb.vector_store import VectorPoint, ensure_index, upsert_points


def _worker_id() -> str:
    return (os.getenv("WORKER_ID") or "").strip() or f"{socket.gethostname()}:{os.getpid()}"


def process_job(payload: dict[str, Any], *, worker_id: str) -> None:
    job_id = uuid.UUID(payload["job_id"])
    chatbot_id = uuid.UUID(payload["chatbot_id"])
    file_id = uuid.UUID(payload["file_id"])
    job = get_job(chatbot_id, job_id)
    file = get_file(chatbot_id, file_id)
    if not job or not file or job["file_id"] != str(file_id):
        raise ValueError("Ingestion job does not match its file and chatbot")
    if job["status"] == "completed" or file.get("deleted_at"):
        return
    if file["s3_key"] != payload["s3_key"] or file["file_extension"] != payload["file_extension"]:
        raise ValueError("Ingestion payload does not match stored document")

    set_job_status(chatbot_id, job_id, "processing", worker_id=worker_id,
                   started_at=datetime.now(timezone.utc))
    set_file_status(chatbot_id, file_id, "processing", processing_error="")

    with tempfile.TemporaryDirectory(prefix="rag_ingest_") as tmpdir:
        local_path = Path(tmpdir) / f"source.{file['file_extension']}"
        download_to_path(key=file["s3_key"], path=local_path)
        docs = load_documents(local_path, file["file_extension"])
        total_pages = page_count(docs)
        chunks = split_documents(docs)
        if not chunks:
            raise ValueError("Document has no extractable text")
        embeddings = get_embeddings()
        vectors = []
        for offset in range(0, len(chunks), 32):
            batch = chunks[offset : offset + 32]
            embedded = embeddings.embed_documents([chunk.page_content for chunk in batch])
            if len(embedded) != len(batch):
                raise RuntimeError("Embedding count does not match chunk count")
            vectors.extend(embedded)
        ensure_index(vector_size=len(vectors[0]))

        points = []
        for idx, (chunk, vector) in enumerate(zip(chunks, vectors)):
            point_id = str(uuid.uuid5(file_id, str(idx)))
            points.append(VectorPoint(
                point_id=point_id, vector=vector, chatbot_id=str(chatbot_id),
                file_id=str(file_id), chunk_id=point_id,
                page=chunk.metadata.get("page"), chunk_index=idx,
            ))
        upsert_points(points)

        total_tokens = 0
        for idx, (chunk, point) in enumerate(zip(chunks, points)):
            text = chunk.page_content or ""
            token_count = len(text.split())
            total_tokens += token_count
            add_chunk(
                chatbot_id, file_id, chunk_index=idx, chunk_text=text,
                token_count=token_count, embedding_model=getattr(embeddings, "model_id", None),
                vector_document_id=point.point_id,
                metadata={"source": file["s3_key"], "page": chunk.metadata.get("page")},
            )

        # A deletion during processing must not make the file visible again.
        if get_file(chatbot_id, file_id).get("deleted_at"):
            return
        set_file_status(
            chatbot_id, file_id, "completed", processed_at=datetime.now(timezone.utc),
            total_pages=total_pages, total_chunks=len(chunks), total_tokens=total_tokens,
            embedding_model=getattr(embeddings, "model_id", ""),
        )
        set_job_status(chatbot_id, job_id, "completed", completed_at=datetime.now(timezone.utc))


def run_forever() -> None:
    worker_id = _worker_id()
    logger.info("RAG ingestion worker starting (%s)", worker_id)
    while True:
        item = reserve_job(timeout_s=10)
        if not item:
            continue
        try:
            process_job(item.payload, worker_id=worker_id)
        except Exception as exc:
            logger.exception("Ingestion job failed: %s", exc)
            try:
                chatbot_id = uuid.UUID(item.payload["chatbot_id"])
                job_id = uuid.UUID(item.payload["job_id"])
                file_id = uuid.UUID(item.payload["file_id"])
                job = get_job(chatbot_id, job_id)
                retry_count = int(job.get("retry_count", 0)) + 1 if job else 3
                if job:
                    status = "failed" if retry_count >= 3 else "queued"
                    set_job_status(chatbot_id, job_id, status, retry_count=retry_count,
                                   error_message=str(exc), completed_at=datetime.now(timezone.utc))
                    set_file_status(chatbot_id, file_id, status, processing_error=str(exc))
                if retry_count < 3:
                    requeue_job(item)
                else:
                    ack_job(item)
            except Exception:
                logger.exception("Unable to record or requeue failed job")
        else:
            ack_job(item)


if __name__ == "__main__":
    run_forever()
