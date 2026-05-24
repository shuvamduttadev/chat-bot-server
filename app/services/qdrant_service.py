from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.core.config import QDRANT_URL


COLLECTION_NAME = "chatbot_documents"


def _require_qdrant_url() -> str:
    if not QDRANT_URL:
        raise RuntimeError("QDRANT_URL is not configured.")
    return QDRANT_URL


@lru_cache(maxsize=1)
def get_qdrant_client() -> QdrantClient:
    return QdrantClient(url=_require_qdrant_url())


def ensure_collection(*, vector_size: int) -> None:
    client = get_qdrant_client()
    collections = client.get_collections()
    if any(c.name == COLLECTION_NAME for c in collections.collections):
        return
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=qm.VectorParams(size=vector_size, distance=qm.Distance.COSINE),
    )


@dataclass(frozen=True)
class SearchResult:
    point_id: str
    score: float
    payload: dict[str, Any]


def upsert_points(points: list[qm.PointStruct]) -> None:
    client = get_qdrant_client()
    client.upsert(collection_name=COLLECTION_NAME, points=points)


def search(
    *,
    query_vector: list[float],
    chatbot_id: str,
    limit: int,
) -> list[SearchResult]:
    client = get_qdrant_client()
    query_filter = qm.Filter(
        must=[
            qm.FieldCondition(
                key="chatbot_id",
                match=qm.MatchValue(value=chatbot_id),
            )
        ]
    )
    if hasattr(client, "query_points"):
        response = client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
        results = response.points
    else:
        results = client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
    out: list[SearchResult] = []
    for r in results:
        out.append(
            SearchResult(
                point_id=str(r.id),
                score=float(r.score or 0.0),
                payload=dict(r.payload or {}),
            )
        )
    return out
