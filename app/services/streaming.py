"""Text streaming through LangChain's Bedrock Converse integration."""

from collections.abc import AsyncIterator

from starlette.concurrency import run_in_threadpool

from app.core.bedrock_client import get_chat_model


async def stream_chat(
    messages: list[dict], model: str | None = None, region_name: str | None = None
) -> AsyncIterator[str]:
    # Model construction may resolve AWS credentials/profile metadata over HTTP.
    client = await run_in_threadpool(get_chat_model, model, region_name)
    stream = client.astream(messages)
    try:
        async for chunk in stream:
            content = chunk.content
            if isinstance(content, str):
                if content:
                    yield content
            elif isinstance(content, list):
                # Bedrock streams text alongside metadata/tool/reasoning blocks.
                # Only visible assistant text belongs in the chat transcript.
                for block in content:
                    if isinstance(block, str) and block:
                        yield block
                    elif (
                        isinstance(block, dict)
                        and block.get("type") == "text"
                        and block.get("text")
                    ):
                        yield block["text"]
    finally:
        await stream.aclose()
