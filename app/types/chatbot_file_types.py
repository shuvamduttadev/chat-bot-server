import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ChatbotFileResponse(BaseModel):
    id: uuid.UUID
    chatbot_id: uuid.UUID

    file_name: str
    original_file_name: str
    s3_key: str
    s3_url: str
    mime_type: str
    file_extension: str
    file_size: int
    content_hash: str

    embedding_model: Optional[str] = None
    total_pages: Optional[int] = None
    total_chunks: Optional[int] = None
    total_tokens: Optional[int] = None

    status: str
    processing_error: Optional[str] = None
    processed_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

