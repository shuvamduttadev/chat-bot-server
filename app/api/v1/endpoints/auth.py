from __future__ import annotations

import json
import time
import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError

from app.core.config import OPENAI_API_KEY, OPENAI_MODEL
from app.core.logger import logger
from app.core.openai_client import DEFAULT_HEADERS
from app.services.context import build_llm_messages
from app.services.files import persist_user_files
from app.services.history import history_path, load_history, save_history
from app.services.streaming import stream_chat

router = APIRouter(prefix="/auth", tags=["auth"])