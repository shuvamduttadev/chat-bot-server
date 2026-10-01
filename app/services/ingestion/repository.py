from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chatbot_file_chunks import ChatbotFileChunk
from app.models.chatbot_files import ChatbotFile
from app.models.ingestion_jobs import IngestionJob


def list_chatbot_files(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    include_deleted: bool = False,
) -> list[ChatbotFile]:
    stmt = select(ChatbotFile).where(ChatbotFile.chatbot_id == chatbot_id)
    if not include_deleted:
        stmt = stmt.where(ChatbotFile.deleted_at.is_(None))
    stmt = stmt.order_by(ChatbotFile.created_at.desc())
    return list(session.scalars(stmt).all())


def soft_delete_chatbot_file(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    file_id: uuid.UUID,
) -> Optional[ChatbotFile]:
    record = session.get(ChatbotFile, file_id)
    if not record or record.chatbot_id != chatbot_id or record.deleted_at is not None:
        return None

    record.status = "deleted"
    record.deleted_at = datetime.now(timezone.utc)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def create_chatbot_file(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    file_name: str,
    original_file_name: str,
    s3_key: str,
    s3_url: str,
    mime_type: str,
    file_extension: str,
    file_size: int,
    content_hash: str,
    embedding_model: Optional[str] = None,
) -> ChatbotFile:
    record = ChatbotFile(
        chatbot_id=chatbot_id,
        file_name=file_name,
        original_file_name=original_file_name,
        s3_key=s3_key,
        s3_url=s3_url,
        mime_type=mime_type,
        file_extension=file_extension,
        file_size=file_size,
        content_hash=content_hash,
        embedding_model=embedding_model,
        status="queued",
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def create_ingestion_job(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    file_id: uuid.UUID,
    job_type: str = "file_ingestion",
) -> IngestionJob:
    job = IngestionJob(
        chatbot_id=chatbot_id,
        file_id=file_id,
        job_type=job_type,
        status="queued",
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def set_file_status(
    session: Session,
    *,
    file_id: uuid.UUID,
    status: str,
    error: Optional[str] = None,
    processed_at: Optional[datetime] = None,
    total_pages: Optional[int] = None,
    total_chunks: Optional[int] = None,
    total_tokens: Optional[int] = None,
    embedding_model: Optional[str] = None,
    commit: bool = True,
) -> None:
    record = session.get(ChatbotFile, file_id)
    if not record:
        return
    record.status = status
    record.processing_error = error
    if processed_at is not None:
        record.processed_at = processed_at
    if total_pages is not None:
        record.total_pages = total_pages
    if total_chunks is not None:
        record.total_chunks = total_chunks
    if total_tokens is not None:
        record.total_tokens = total_tokens
    if embedding_model is not None:
        record.embedding_model = embedding_model
    session.add(record)
    if commit:
        session.commit()


def set_job_status(
    session: Session,
    *,
    job_id: uuid.UUID,
    status: str,
    worker_id: Optional[str] = None,
    error_message: Optional[str] = None,
    started_at: Optional[datetime] = None,
    completed_at: Optional[datetime] = None,
    commit: bool = True,
) -> None:
    job = session.get(IngestionJob, job_id)
    if not job:
        return
    job.status = status
    if worker_id is not None:
        job.worker_id = worker_id
    if error_message is not None:
        job.error_message = error_message
    if started_at is not None:
        job.started_at = started_at
    if completed_at is not None:
        job.completed_at = completed_at
    session.add(job)
    if commit:
        session.commit()


def add_chunk(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    file_id: uuid.UUID,
    chunk_index: int,
    chunk_text: str,
    token_count: int,
    embedding_model: Optional[str],
    vector_document_id: str,
    metadata: dict[str, Any],
) -> ChatbotFileChunk:
    chunk = ChatbotFileChunk(
        chatbot_id=chatbot_id,
        file_id=file_id,
        chunk_index=chunk_index,
        chunk_text=chunk_text,
        token_count=token_count,
        embedding_model=embedding_model,
        vector_document_id=vector_document_id,
        chunk_metadata=metadata,
    )
    session.add(chunk)
    # The ingestion worker commits all chunks together with file completion.
    return chunk


def get_file(session: Session, file_id: uuid.UUID) -> Optional[ChatbotFile]:
    return session.get(ChatbotFile, file_id)


def get_chunks_by_point_ids(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    point_ids: list[str],
) -> list[ChatbotFileChunk]:
    if not point_ids:
        return []
    stmt = (
        select(ChatbotFileChunk)
        .join(ChatbotFile, ChatbotFile.id == ChatbotFileChunk.file_id)
        .where(ChatbotFile.deleted_at.is_(None), ChatbotFile.status == "completed")
        .where(ChatbotFileChunk.chatbot_id == chatbot_id)
        .where(ChatbotFileChunk.vector_document_id.in_(point_ids))
    )
    return list(session.scalars(stmt).all())
