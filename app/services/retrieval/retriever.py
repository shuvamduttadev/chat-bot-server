"""Tenant scoped retrieval with an explicit context budget."""

import uuid

from app.core.config import (
    OPENSEARCH_ENDPOINT,
    RAG_MAX_CONTEXT_CHARS,
    RAG_MIN_SCORE,
    SEMANTIC_SEARCH_TOP_K,
)
from app.db.session import SessionLocal
from app.schemas.ai_chat import Source
from app.services.embeddings.embedder import get_embeddings
from app.services.ingestion.repository import get_chunks_by_point_ids
from app.services.vectordb.vector_store import search


def retrieve(chatbot_id: uuid.UUID, query: str) -> tuple[str, list[Source]]:
    if not OPENSEARCH_ENDPOINT:
        raise RuntimeError("OPENSEARCH_ENDPOINT is not configured")
    vector = get_embeddings().embed_query(query)
    hits = search(query_vector=vector, chatbot_id=str(chatbot_id), limit=SEMANTIC_SEARCH_TOP_K)
    with SessionLocal() as session:
        chunks = get_chunks_by_point_ids(
            session, chatbot_id=chatbot_id, point_ids=[hit.point_id for hit in hits]
        )
    by_point = {chunk.vector_document_id: chunk for chunk in chunks}
    passages: list[str] = []
    sources: list[Source] = []
    remaining = RAG_MAX_CONTEXT_CHARS
    for hit in hits:
        chunk = by_point.get(hit.point_id)
        if not chunk or hit.score < RAG_MIN_SCORE or remaining <= 0:
            continue
        text = chunk.chunk_text.strip()[:remaining]
        if not text:
            continue
        passages.append(f"[{len(sources) + 1}] {text}")
        remaining -= len(text)
        sources.append(
            Source(
                file_id=chunk.file_id,
                chunk_id=chunk.id,
                page=(chunk.chunk_metadata or {}).get("page"),
                score=hit.score,
            )
        )
    return "\n\n".join(passages), sources
