"""Read-only view of chatbot configuration owned by the Node backend."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Chatbot(Base):
    __tablename__ = "chatbots"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(nullable=True)
    model_region: Mapped[Optional[str]] = mapped_column(nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
