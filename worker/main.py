from __future__ import annotations

# Allow running as `python worker/main.py` (script) as well as `python -m worker.main` (module).
if __name__ == "__main__" and (__package__ is None or __package__ == ""):
    import sys
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[1]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

import os
import socket
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client.http import models as qm
from sqlmodel import Session

from app.core.config import EMBEDDING_CHUNK_OVERLAP, EMBEDDING_CHUNK_SIZE
from app.core.logger import logger
from app.db.session import engine
from app.services.chatbot_file_services import (
    add_chunk,
    get_file,
    set_file_status,
    set_job_status,
)
from app.services.embedding_service import get_embeddings
from app.services.qdrant_service import ensure_collection, upsert_points
from app.services.redis_queue import ack_job, requeue_job, reserve_job
from app.services.s3_service import download_to_path
from app.schemas.ingestion_jobs import IngestionJob


def _worker_id() -> str:
    explicit = (os.getenv("WORKER_ID") or "").strip()
    if explicit:
        return explicit
    return f"{socket.gethostname()}:{os.getpid()}"


def _token_estimate(text: str) -> int:
    return len((text or "").split())


def _load_documents(path: Path, ext: str):
    if ext == "pdf":
        return PyPDFLoader(str(path)).load()
    if ext == "docx" or ext == "doc":
        return Docx2txtLoader(str(path)).load()
    if ext == "txt":
        return TextLoader(str(path), autodetect_encoding=True).load()
    raise ValueError(f"Unsupported extension: {ext}")


def _pages_count(docs: list) -> int | None:
    pages: set[int] = set()
    for d in docs:
        try:
            p = d.metadata.get("page")
        except Exception:
            p = None
        if isinstance(p, int):
            pages.add(p)
    if pages:
        return max(pages) + 1
    return None


def process_job(payload: dict[str, Any], *, worker_id: str) -> None:
    job_id = uuid.UUID(payload["job_id"])
    chatbot_id = uuid.UUID(payload["chatbot_id"])
    file_id = uuid.UUID(payload["file_id"])
    s3_key = str(payload["s3_key"])
    ext = str(payload["file_extension"]).lower()

    embeddings = get_embeddings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=EMBEDDING_CHUNK_SIZE,
        chunk_overlap=EMBEDDING_CHUNK_OVERLAP,
    )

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

        docs = _load_documents(local_path, ext)
        total_pages = _pages_count(docs)
        chunks = splitter.split_documents(docs)

        texts = [c.page_content for c in chunks]
        vectors = embeddings.embed_documents(texts)
        if not vectors:
            raise RuntimeError("No embeddings generated.")

        ensure_collection(vector_size=len(vectors[0]))

        points: list[qm.PointStruct] = []
        point_ids: list[str] = []

        for idx, (chunk, vector) in enumerate(zip(chunks, vectors)):
            chunk_id = uuid.uuid4()
            point_id = str(uuid.uuid4())
            point_ids.append(point_id)
            meta = {
                "chatbot_id": str(chatbot_id),
                "file_id": str(file_id),
                "chunk_id": str(chunk_id),
                "source": s3_key,
                "page": chunk.metadata.get("page"),
                "chunk_index": idx,
            }
            points.append(
                qm.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=meta,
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
                    qdrant_point_id=point_id,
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
            )
            set_job_status(
                session,
                job_id=job_id,
                status="completed",
                completed_at=datetime.now(timezone.utc),
            )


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
            # Ensure Redis processing list doesn't grow unbounded.
            ack_job(item)


if __name__ == "__main__":
    run_forever()
