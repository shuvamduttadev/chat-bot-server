from __future__ import annotations

import base64
import mimetypes
import uuid
from pathlib import Path
from typing import Dict, List, Tuple

from fastapi import UploadFile

from ..core.config import ALLOWED_EXTS, MAX_EXTRACT_CHARS, MAX_FILE_MB, UPLOAD_DIR
from ..core.logger import logger


def safe_stem(name: str) -> str:
    stem = Path(name).stem
    cleaned = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem)
    return cleaned or "file"


def stored_name(original: str, ext: str) -> str:
    return f"{safe_stem(original)}_{uuid.uuid4().hex[:8]}.{ext}"


def extract_text_content(path: Path, ext: str) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")[:MAX_EXTRACT_CHARS]
    except Exception:  # pragma: no cover
        return ""


def file_to_base64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def guess_mime(ext: str, original: str) -> str:
    mime, _ = mimetypes.guess_type(f"x.{ext}")
    if not mime:
        mime, _ = mimetypes.guess_type(original)
    return mime or "application/octet-stream"


def _validate_extension(ext: str, original: str) -> Tuple[str, bool]:
    if not ext:
        ext = Path(original).suffix.lower().lstrip(".")
    return ext, ext in ALLOWED_EXTS


async def persist_user_files(files: List[UploadFile]) -> Tuple[List[Dict], List[str]]:
    file_refs: List[Dict] = []
    warnings: List[str] = []

    for upload in files:
        original = upload.filename or "file"
        ext = Path(original).suffix.lower().lstrip(".")
        ext, allowed = _validate_extension(ext, original)

        if not allowed:
            warnings.append(f"Skipped '{original}': unsupported type .{ext}")
            continue

        data = await upload.read()
        if len(data) > MAX_FILE_MB * 1024 * 1024:
            warnings.append(f"Skipped '{original}': exceeds {MAX_FILE_MB} MB limit")
            continue

        stored = stored_name(original, ext)
        target = UPLOAD_DIR / stored
        target.write_bytes(data)

        mime = guess_mime(ext, original)
        file_refs.append(
            {
                "type": "file_ref",
                "name": original,
                "stored": stored,
                "ext": ext,
                "mime": mime,
                "size": len(data),
            }
        )
        logger.info("Saved %s → %s (%d bytes)", original, stored, len(data))

    return file_refs, warnings

