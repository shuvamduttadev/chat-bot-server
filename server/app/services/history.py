from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from ..core.config import HISTORY_DIR
from ..core.logger import logger


def history_path(session_id: str) -> Path:
    safe = "".join(char for char in session_id if char.isalnum() or char == "-")[:64]
    safe = safe or "session"
    return HISTORY_DIR / f"{safe}.json"


def load_history(session_id: str) -> List[Dict]:
    path = history_path(session_id)
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # pragma: no cover - defensive
        logger.warning("Corrupt history for %s, resetting", session_id)
        return []


def save_history(session_id: str, turns: List[Dict]) -> None:
    history_path(session_id).write_text(
        json.dumps(turns, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
