from __future__ import annotations

import uuid
from typing import Optional

from sqlmodel import Session

from app.core.config import QDRANT_URL, SEMANTIC_SEARCH_TOP_K, SYSTEM_PROMPT
from app.core.logger import logger
from app.services.chatbot_file_services import get_chunks_by_point_ids
from app.services.embedding_service import get_embeddings
from app.services.qdrant_service import search


def build_rag_system_prompt(
    *,
    session: Session,
    chatbot_id: uuid.UUID,
    user_message: str,
) -> str:
    message = (user_message or "").strip()
    if not message:
        return SYSTEM_PROMPT
    if not QDRANT_URL:
        return SYSTEM_PROMPT

    try:
        embeddings = get_embeddings()
        query_vector = embeddings.embed_query(message)
        results = search(
            query_vector=query_vector,
            chatbot_id=str(chatbot_id),
            limit=SEMANTIC_SEARCH_TOP_K,
        )
        point_ids = [r.point_id for r in results]
        chunks = get_chunks_by_point_ids(session, chatbot_id=chatbot_id, point_ids=point_ids)
        by_point_id = {c.qdrant_point_id: c for c in chunks if c.qdrant_point_id}
        ordered_texts: list[str] = []
        for pid in point_ids:
            chunk = by_point_id.get(pid)
            if chunk and chunk.chunk_text:
                ordered_texts.append(chunk.chunk_text)

        context = "\n\n".join(ordered_texts).strip()
    except Exception:
        logger.exception("RAG retrieval failed; falling back to default prompt")
        return SYSTEM_PROMPT

    if not context:
        return SYSTEM_PROMPT

    return f"""
You are an intelligent AI assistant helping users by answering questions from uploaded documents.

Your goal is to provide accurate, direct, natural answers.

IMPORTANT INSTRUCTIONS:

1. Carefully analyze:
   - tables
   - totals
   - statistics
   - vacancy counts
   - numerical values

2. When multiple numbers exist:
   - identify the FINAL TOTAL correctly
   - avoid selecting random nearby numbers

3. In vacancy/job tables:
   - category-wise numbers may appear first
   - overall totals usually appear in TOTAL rows

4. Pay special attention to:
   - TOTAL
   - Grand Total
   - Overall Total
   - Summary rows

5. Think carefully before answering numerical questions.

STRICT RULES:

- Never hallucinate
- Never invent information
- Never mention:
  - context
  - retrieval
  - uploaded documents
  - provided information

- If answer unavailable:
  Reply ONLY:
  "I could not find any information related to this."

- Keep answers concise and professional.

CONTEXT:
{context}
""".strip()

