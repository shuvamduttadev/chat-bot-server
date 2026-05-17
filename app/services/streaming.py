from __future__ import annotations

from typing import AsyncIterator, Dict, List

from app.core.logger import logger
from app.core.openai_client import get_client


async def stream_chat(messages: List[Dict], model: str) -> AsyncIterator[str]:
    client = get_client()
    response = await client.chat.completions.create(
        model=model,
        messages=messages,  # type: ignore[arg-type]
        stream=True,
    )
    async for chunk in response:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta

    logger.debug("Finished streaming chat response")
