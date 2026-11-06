"""DynamoDB document, job, and chunk records scoped to a chatbot partition."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from app.services import dynamodb as db


def get_file(chatbot_id: uuid.UUID, file_id: uuid.UUID) -> dict[str, Any] | None:
    return db.get(chatbot_id, f"FILE#{file_id}")


def list_chatbot_files(chatbot_id: uuid.UUID) -> list[dict[str, Any]]:
    return sorted(
        (item for item in db.query(chatbot_id, "FILE#") if not item.get("deleted_at")),
        key=lambda item: item["created_at"], reverse=True,
    )


def create_chatbot_file(chatbot_id: uuid.UUID, **fields: Any) -> dict[str, Any]:
    file_id = uuid.UUID(fields.pop("id")) if "id" in fields else uuid.uuid4()
    item = {"id": str(file_id), "chatbot_id": str(chatbot_id), "status": "queued",
            "created_at": db.now(), **fields}
    db.put(chatbot_id, f"FILE#{file_id}", item, new=True)
    return item


def create_ingestion_job(chatbot_id: uuid.UUID, file_id: uuid.UUID) -> dict[str, Any]:
    job_id = uuid.uuid4()
    item = {"id": str(job_id), "chatbot_id": str(chatbot_id), "file_id": str(file_id),
            "job_type": "file_ingestion", "status": "queued", "retry_count": 0,
            "created_at": db.now()}
    db.put(chatbot_id, f"JOB#{job_id}", item, new=True)
    return item


def get_job(chatbot_id: uuid.UUID, job_id: uuid.UUID) -> dict[str, Any] | None:
    return db.get(chatbot_id, f"JOB#{job_id}")


def set_file_status(chatbot_id: uuid.UUID, file_id: uuid.UUID, status: str, **fields: Any) -> None:
    values = {"status": status, "updated_at": db.now()}
    values.update({k: v.isoformat() if isinstance(v, datetime) else v for k, v in fields.items() if v is not None})
    db.update(chatbot_id, f"FILE#{file_id}", values)


def set_job_status(chatbot_id: uuid.UUID, job_id: uuid.UUID, status: str, **fields: Any) -> None:
    values = {"status": status}
    values.update({k: v.isoformat() if isinstance(v, datetime) else v for k, v in fields.items() if v is not None})
    db.update(chatbot_id, f"JOB#{job_id}", values)


def add_chunk(chatbot_id: uuid.UUID, file_id: uuid.UUID, *, chunk_index: int,
              chunk_text: str, token_count: int, embedding_model: str | None,
              vector_document_id: str, metadata: dict[str, Any]) -> None:
    db.put(chatbot_id, f"CHUNK#{vector_document_id}", {
        "id": vector_document_id, "file_id": str(file_id), "chunk_index": chunk_index,
        "chunk_text": chunk_text, "token_count": token_count,
        "embedding_model": embedding_model or "", "metadata": metadata,
    })


def get_chunks_by_point_ids(chatbot_id: uuid.UUID, point_ids: list[str]) -> list[dict[str, Any]]:
    chunks = [db.get(chatbot_id, f"CHUNK#{point_id}") for point_id in point_ids]
    files = {item["file_id"] for item in chunks if item}
    active = {file_id for file_id in files if (
        (file := get_file(chatbot_id, uuid.UUID(file_id)))
        and file.get("status") == "completed" and not file.get("deleted_at")
    )}
    return [item for item in chunks if item and item["file_id"] in active]


def soft_delete_chatbot_file(chatbot_id: uuid.UUID, file_id: uuid.UUID) -> None:
    db.update(chatbot_id, f"FILE#{file_id}", {"status": "deleted", "deleted_at": db.now()})
