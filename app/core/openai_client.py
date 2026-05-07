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


def get_client() -> AsyncOpenAI:
    """Build a reusable AsyncOpenAI client with shared config."""
    return AsyncOpenAI(
        api_key=OPENAI_API_KEY or "sk-placeholder",
        base_url=OPENAI_BASE_URL,
        timeout=OPENAI_TIMEOUT,
        default_headers=DEFAULT_HEADERS,
    )
