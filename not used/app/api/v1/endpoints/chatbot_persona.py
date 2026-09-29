# import hashlib
# import os
# import uuid
# from pathlib import Path
# from typing import Optional, Annotated

# from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
# from starlette.concurrency import run_in_threadpool
# from sqlalchemy.orm import Session

# from app.core.config import EMBEDDING_MODEL
# from app.db.session import get_session
# from app.services.chatbot_services import get_chatbot_by_id
# from app.services.chatbot_file_services import create_chatbot_file, create_ingestion_job
# from app.services.redis_queue import enqueue_job
# from app.services.s3_service import upload_fileobj
# from app.schemas.api_response_types import APIResponse


# router = APIRouter(prefix="/chatbot/persona", tags=["File"])