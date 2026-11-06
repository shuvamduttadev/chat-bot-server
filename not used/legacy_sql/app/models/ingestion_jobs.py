import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbots.id"), index=True, nullable=False
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbot_files.id"), index=True, nullable=False
    )
    job_type: Mapped[str] = mapped_column(nullable=False, index=True)
    status: Mapped[str] = mapped_column(default="queued", index=True, nullable=False)
    retry_count: Mapped[int] = mapped_column(default=0, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(default=None, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(default=None, nullable=True)
    worker_id: Mapped[Optional[str]] = mapped_column(default=None, index=True, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
