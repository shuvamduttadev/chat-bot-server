from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from ..core.config import CONTEXT_TURNS, IMAGE_EXTS, SYSTEM_PROMPT, TEXT_EXTS, UPLOAD_DIR
from ..core.logger import logger
from .files import extract_text_content, file_to_base64, guess_mime


def _clone_content(content: Any) -> Any:
    if isinstance(content, list):
        return content.copy()
    return content


def _merge_turn_content(existing: Any, new: Any) -> Any:
    if existing is None:
        return new
    if new is None:
        return existing
    if isinstance(existing, list):
        merged = existing.copy()
        if isinstance(new, list):
            merged.extend(new)
        else:
            merged.append(new)
        return merged
    if isinstance(new, list):
        return [existing, *new]
    existing_str = str(existing).strip()
    new_str = str(new).strip()
    if existing_str and new_str:
        return f"{existing_str}\n{new_str}"
    return existing_str or new_str


def _sanitize_turns(turns: List[Dict]) -> List[Dict]:
    sanitized: List[Dict] = []
    for turn in turns:
        role = turn.get("role", "user")
        content = _clone_content(turn.get("content"))
        if sanitized and sanitized[-1].get("role") == role:
            sanitized[-1]["content"] = _merge_turn_content(
                sanitized[-1].get("content"),
                content,
            )
        else:
            sanitized.append({"role": role, "content": content})
    return sanitized


def build_llm_messages(turns: List[Dict], *, system_prompt: str | None = None) -> List[Dict]:
    messages: List[Dict] = [{"role": "system", "content": system_prompt or SYSTEM_PROMPT}]
    sanitized = _sanitize_turns(turns)
    start_idx = max(0, len(sanitized) - CONTEXT_TURNS)
    if (
        start_idx > 0
        and start_idx < len(sanitized)
        and sanitized[start_idx].get("role") == "assistant"
    ):
        start_idx = max(0, start_idx - 1)
    recent = sanitized[start_idx:]

    logger.debug("Building LLM messages (%d recent turns)", len(recent))

    for turn in recent:
        role = turn.get("role", "user")
        parts = turn.get("content", [])

        if isinstance(parts, str):
            messages.append({"role": role, "content": parts})
            continue

        content_blocks: List[Dict] = []
        for part in parts:
            if part.get("type") == "text":
                content_blocks.append({"type": "text", "text": part["text"]})
                continue

            if part.get("type") == "file_ref":
                ext = part.get("ext", "")
                stored = part.get("stored", "")
                name = part.get("name", stored)
                mime = part.get("mime", guess_mime(ext, name))
                fpath = UPLOAD_DIR / stored

                if not fpath.exists():
                    content_blocks.append(
                        {
                            "type": "text",
                            "text": f"[File '{name}' was shared but is no longer available on disk]",
                        }
                    )
                    continue

                if ext in IMAGE_EXTS:
                    b64 = file_to_base64(fpath)
                    content_blocks.append(
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"},
                        }
                    )
                    continue

                if ext == "pdf":
                    content_blocks.append(
                        {
                            "type": "text",
                            "text": (
                                f"[User shared PDF: '{name}'. PDF content extraction is currently unavailable."
                                " Please paste the relevant text.]"
                            ),
                        }
                    )
                    continue

                if ext in TEXT_EXTS:
                    text = extract_text_content(fpath, ext)
                    content_blocks.append(
                        {
                            "type": "text",
                            "text": f"Contents of '{name}':\n```{text}```",
                        }
                    )
                    continue

                content_blocks.append(
                    {
                        "type": "text",
                        "text": f"[User shared file: '{name}' ({ext.upper()})]",
                    }
                )

        if content_blocks:
            if role == "assistant":
                text_only = " ".join(
                    block["text"] for block in content_blocks if block.get("type") == "text"
                )
                messages.append({"role": role, "content": text_only})
            else:
                messages.append({"role": role, "content": content_blocks})

    return messages
