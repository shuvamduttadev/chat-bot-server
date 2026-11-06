"""AWS OpenSearch Serverless vector collection adapter."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from urllib.parse import urlparse

import boto3
from opensearchpy import AWSV4SignerAuth, OpenSearch, RequestsHttpConnection

from app.core.config import AWS_REGION, MAX_DOCUMENT_CHUNKS, OPENSEARCH_ENDPOINT, OPENSEARCH_INDEX


@dataclass(frozen=True)
class SearchResult:
    point_id: str
    score: float
    payload: dict[str, Any]


@dataclass(frozen=True)
class VectorPoint:
    point_id: str
    vector: list[float]
    chatbot_id: str
    file_id: str
    chunk_id: str
    page: int | None
    chunk_index: int


@lru_cache(maxsize=1)
def get_client() -> OpenSearch:
    parsed = urlparse(OPENSEARCH_ENDPOINT)
    if parsed.scheme != "https" or not parsed.hostname or parsed.path not in ("", "/"):
        raise RuntimeError("OPENSEARCH_ENDPOINT must be an HTTPS collection URL")
    credentials = boto3.Session().get_credentials()
    if credentials is None:
        raise RuntimeError("AWS credentials are required for OpenSearch Serverless")
    return OpenSearch(
        hosts=[{"host": parsed.hostname, "port": 443}],
        http_auth=AWSV4SignerAuth(credentials, AWS_REGION, "aoss"),
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        pool_maxsize=20,
        timeout=30,
    )


def ensure_index(*, vector_size: int) -> None:
    if vector_size < 1:
        raise ValueError("Vector dimension must be positive")
    client = get_client()
    if not client.indices.exists(index=OPENSEARCH_INDEX):
        try:
            client.indices.create(
                index=OPENSEARCH_INDEX,
                body={
                    "settings": {"index.knn": True},
                    "mappings": {
                        "properties": {
                            "vector": {
                                "type": "knn_vector",
                                "dimension": vector_size,
                                "method": {
                                    "name": "hnsw",
                                    "engine": "faiss",
                                    "space_type": "cosinesimil",
                                },
                            },
                            "chatbot_id": {"type": "keyword"},
                            "file_id": {"type": "keyword"},
                            "chunk_id": {"type": "keyword"},
                            "page": {"type": "integer"},
                            "chunk_index": {"type": "integer"},
                        }
                    },
                },
            )
        except Exception:
            if not client.indices.exists(index=OPENSEARCH_INDEX):
                raise
    mapping = client.indices.get_mapping(index=OPENSEARCH_INDEX)
    actual = mapping[OPENSEARCH_INDEX]["mappings"]["properties"]["vector"]["dimension"]
    if int(actual) != vector_size:
        raise ValueError("Existing vector index dimension does not match embedding model")


def upsert_points(points: list[VectorPoint]) -> None:
    if not points:
        return
    lines: list[str] = []
    for point in points:
        lines.append(json.dumps({"index": {"_index": OPENSEARCH_INDEX, "_id": point.point_id}}))
        lines.append(
            json.dumps(
                {
                    "vector": point.vector,
                    "chatbot_id": point.chatbot_id,
                    "file_id": point.file_id,
                    "chunk_id": point.chunk_id,
                    "page": point.page,
                    "chunk_index": point.chunk_index,
                }
            )
        )
    response = get_client().bulk(body="\n".join(lines) + "\n")
    if response.get("errors"):
        raise RuntimeError("OpenSearch rejected one or more vector documents")


def delete_file_points(chatbot_id: str, file_id: str) -> None:
    client = get_client()
    if client.indices.exists(index=OPENSEARCH_INDEX):
        result = client.search(
            index=OPENSEARCH_INDEX,
            body={"size": MAX_DOCUMENT_CHUNKS, "_source": False,
                  "query": {"bool": {"filter": [
                      {"term": {"chatbot_id": chatbot_id}}, {"term": {"file_id": file_id}},
                  ]}}},
        )
        hits = result["hits"]["hits"]
        if hits:
            lines = [json.dumps({"delete": {"_index": OPENSEARCH_INDEX, "_id": hit["_id"]}})
                     for hit in hits]
            response = client.bulk(body="\n".join(lines) + "\n")
            if response.get("errors"):
                raise RuntimeError("OpenSearch rejected one or more vector deletions")


def search(*, query_vector: list[float], chatbot_id: str, limit: int) -> list[SearchResult]:
    client = get_client()
    if not client.indices.exists(index=OPENSEARCH_INDEX):
        return []
    response = client.search(
        index=OPENSEARCH_INDEX,
        body={
            "size": limit,
            "_source": {"excludes": ["vector"]},
            "query": {
                "knn": {
                    "vector": {
                        "vector": query_vector,
                        "k": limit,
                        "filter": {"term": {"chatbot_id": chatbot_id}},
                    }
                }
            },
        },
    )
    return [
        SearchResult(
            point_id=str(hit["_id"]),
            score=float(hit["_score"]),
            payload=hit.get("_source", {}),
        )
        for hit in response["hits"]["hits"]
    ]
