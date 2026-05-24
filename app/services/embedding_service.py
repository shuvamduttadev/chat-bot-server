from __future__ import annotations

from functools import lru_cache

from langchain_aws import BedrockEmbeddings

from app.core.config import EMBEDDING_MODEL, EMBEDDING_MODEL_REGION


@lru_cache(maxsize=1)
def get_embeddings():
    if not EMBEDDING_MODEL:
        raise RuntimeError("EMBEDDING_MODEL is not configured.")

    # Current implementation targets AWS Bedrock embeddings (model_id + region_name).
    return BedrockEmbeddings(
        model_id=EMBEDDING_MODEL,
        region_name=EMBEDDING_MODEL_REGION,
    )

