"""Cached LangChain chat models using the AWS credential provider chain."""

from functools import lru_cache

from botocore.config import Config
from langchain_aws import ChatBedrockConverse

from app.core.config import (
    BEDROCK_CHAT_MODEL_ID,
    BEDROCK_MAX_TOKENS,
    BEDROCK_READ_TIMEOUT,
    BEDROCK_REGION,
    BEDROCK_TEMPERATURE,
)


@lru_cache(maxsize=16)
def get_chat_model(model_id: str | None = None, region_name: str | None = None):
    model_id = model_id or BEDROCK_CHAT_MODEL_ID
    if not model_id:
        raise RuntimeError("BEDROCK_CHAT_MODEL_ID is not configured.")
    region_name = region_name or BEDROCK_REGION
    config = Config(
        connect_timeout=5,
        read_timeout=BEDROCK_READ_TIMEOUT,
        retries={"mode": "standard", "max_attempts": 3},
    )
    return ChatBedrockConverse(
        model=model_id,
        region_name=region_name,
        max_tokens=BEDROCK_MAX_TOKENS,
        temperature=BEDROCK_TEMPERATURE,
        config=config,
    )
