from __future__ import annotations

import os
import socket
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.logger import logger
from app.db.session import engine
from app.models.chatbot_files import ChatbotFile
from app.models.ingestion_jobs import IngestionJob
from app.services.chunking.chunker import split_documents
from app.services.embeddings.embedder import get_embeddings
from app.services.ingestion.loader import load_documents, page_count
from app.services.ingestion.queue import ack_job, requeue_job, reserve_job
from app.services.ingestion.repository import (
    add_chunk,
    set_file_status,
    set_job_status,
)
from app.services.ingestion.storage import download_to_path
from app.services.vectordb.vector_store import VectorPoint, ensure_index, upsert_points


def _worker_id() -> str:
    explicit = (os.getenv("WORKER_ID") or "").strip()
    if explicit:
        return explicit
    return f"{socket.gethostname()}:{os.getpid()}"


def _token_estimate(text: str) -> int:
    return len((text or "").split())


def process_job(payload: dict[str, Any], *, worker_id: str) -> None:
    job_id = uuid.UUID(payload["job_id"])
    chatbot_id = uuid.UUID(payload["chatbot_id"])
    file_id = uuid.UUID(payload["file_id"])
    s3_key = str(payload["s3_key"])
    ext = str(payload["file_extension"]).lower()

    # SQS delivers at least once. A completed job or deleted file must be a no-op.
    with Session(engine) as session:
        job = session.get(IngestionJob, job_id)
        file = session.get(ChatbotFile, file_id)
        if not job or not file or job.file_id != file_id or file.chatbot_id != chatbot_id:
            raise ValueError("Ingestion job does not match its file and chatbot")
        if job.status == "completed" or file.deleted_at is not None:
            return

    embeddings = get_embeddings()
    with Session(engine) as session:
        set_job_status(
            session,
            job_id=job_id,
            status="processing",
            worker_id=worker_id,
            started_at=datetime.now(timezone.utc),
        )
        set_file_status(session, file_id=file_id, status="processing")

    with tempfile.TemporaryDirectory(prefix="rag_ingest_") as tmpdir:
        local_path = Path(tmpdir) / f"source.{ext}"
        download_to_path(key=s3_key, path=local_path)

        docs = load_documents(local_path, ext)
        total_pages = page_count(docs)
        chunks = split_documents(docs)

        vectors = []
        for offset in range(0, len(chunks), 32):
            batch = chunks[offset : offset + 32]
            embedded = embeddings.embed_documents([c.page_content for c in batch])
            if len(embedded) != len(batch):
                raise RuntimeError("Embedding count does not match chunk count")
            vectors.extend(embedded)

        ensure_index(vector_size=len(vectors[0]))

        points: list[VectorPoint] = []
        point_ids: list[str] = []

        for idx, (chunk, vector) in enumerate(zip(chunks, vectors)):
            chunk_id = uuid.uuid5(file_id, str(idx))
            point_id = str(chunk_id)
            point_ids.append(point_id)
            points.append(
                VectorPoint(
                    point_id=point_id,
                    vector=vector,
                    chatbot_id=str(chatbot_id),
                    file_id=str(file_id),
                    chunk_id=str(chunk_id),
                    page=chunk.metadata.get("page"),
                    chunk_index=idx,
                )
            )

        upsert_points(points)

        total_tokens = 0
        with Session(engine) as session:
            for idx, (chunk, point_id) in enumerate(zip(chunks, point_ids)):
                text = chunk.page_content or ""
                token_count = _token_estimate(text)
                total_tokens += token_count
                meta = {
                    "chatbot_id": str(chatbot_id),
                    "file_id": str(file_id),
                    "source": s3_key,
                    "page": chunk.metadata.get("page"),
                    "chunk_index": idx,
                }
                add_chunk(
                    session,
                    chatbot_id=chatbot_id,
                    file_id=file_id,
                    chunk_index=idx,
                    chunk_text=text,
                    token_count=token_count,
                    embedding_model=getattr(embeddings, "model_id", None),
                    vector_document_id=point_id,
                    metadata=meta,
                )

            set_file_status(
                session,
                file_id=file_id,
                status="completed",
                processed_at=datetime.now(timezone.utc),
                total_pages=total_pages,
                total_chunks=len(chunks),
                total_tokens=total_tokens,
                embedding_model=getattr(embeddings, "model_id", None),
                commit=False,
            )
            set_job_status(
                session,
                job_id=job_id,
                status="completed",
                completed_at=datetime.now(timezone.utc),
                commit=False,
            )
            session.commit()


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
            job = None
            try:
                with Session(engine) as session:
                    job_id = uuid.UUID(item.payload["job_id"])
                    job = session.get(IngestionJob, job_id)
                    retry_count = int(getattr(job, "retry_count", 0) or 0) if job else 0
                    retry_count += 1
                    if job:
                        job.retry_count = retry_count
                        session.add(job)
                        session.commit()

                    set_job_status(
                        session,
                        job_id=job_id,
                        status="failed" if retry_count >= 3 else "queued",
                        error_message=str(exc),
                        completed_at=datetime.now(timezone.utc),
                    )
                    file_id = uuid.UUID(item.payload["file_id"])
                    set_file_status(
                        session,
                        file_id=file_id,
                        status="failed" if retry_count >= 3 else "queued",
                        error=str(exc),
                    )
            finally:
                if "job_id" in item.payload and "file_id" in item.payload:
                    try:
                        if job and retry_count < 3:
                            requeue_job(item)
                        else:
                            ack_job(item)
                    except Exception:
                        ack_job(item)
        else:
            # Acknowledge only after the SQL transaction completes.
            ack_job(item)


if __name__ == "__main__":
    run_forever()
