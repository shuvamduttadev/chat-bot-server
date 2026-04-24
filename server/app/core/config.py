from __future__ import annotations

import os
from pathlib import Path

SERVER_ROOT = Path(__file__).resolve().parents[2]
DOTENV_PATH = SERVER_ROOT / ".env"

if DOTENV_PATH.exists():
    from dotenv import load_dotenv

    load_dotenv(dotenv_path=DOTENV_PATH)

APP_NAME = "AI Support Agent"
API_VERSION = "3.0.0"

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "").strip() or None
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_TIMEOUT = float(os.getenv("OPENAI_TIMEOUT", "60"))
SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful support agent. Answer concisely and helpfully. "
    "When the user shares files or images, analyse them and answer based on their content.",
)
CONTEXT_TURNS = int(os.getenv("CONTEXT_TURNS") or os.getenv("MAX_HISTORY") or "20")
MAX_FILE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
MAX_EXTRACT_CHARS = int(os.getenv("MAX_EXTRACT_CHARS", "12000"))

ALLOWED_EXTS = {
    "jpg", "jpeg", "png", "gif", "webp",
    "pdf",
    "txt", "csv",
    "doc", "docx", "xls", "xlsx",
}
IMAGE_EXTS = {
    "jpg", "jpeg", "png", "gif", "webp",
}
TEXT_EXTS = {
    "txt", "csv",
}

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")

def _parse_allowed_origins(value: str) -> list[str]:
    fragments = [part.strip() for part in value.split(",") if part.strip()]
    if not fragments:
        return ["*"]
    return fragments

ALLOWED_ORIGINS = _parse_allowed_origins(os.getenv("ALLOWED_ORIGINS", "*"))

UPLOAD_DIR = SERVER_ROOT / "uploads"
HISTORY_DIR = SERVER_ROOT / "history"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
HISTORY_DIR.mkdir(parents=True, exist_ok=True)
