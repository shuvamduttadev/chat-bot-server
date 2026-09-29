from __future__ import annotations

import json
import os
from typing import Dict

from openai import AsyncOpenAI

from app.core.config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_TIMEOUT
from app.core.logger import logger


def _parse_default_headers() -> Dict[str, str]:
    raw = os.getenv("OPENAI_DEFAULT_HEADERS", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("OPENAI_DEFAULT_HEADERS is not valid JSON, ignoring")
        return {}
    return {str(key): str(value) for key, value in data.items()}


DEFAULT_HEADERS = _parse_default_headers()


_client: AsyncOpenAI | None = None


def get_client() -> AsyncOpenAI:
    """Build a reusable AsyncOpenAI client with shared config."""
    global _client
    if _client is not None:
        return _client
    _client = AsyncOpenAI(
        api_key=OPENAI_API_KEY or "sk-placeholder",
        base_url=OPENAI_BASE_URL,
        timeout=OPENAI_TIMEOUT,
        default_headers=DEFAULT_HEADERS,
    )

    return _client


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None
