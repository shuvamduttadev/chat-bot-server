import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy import UniqueConstraint
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.user import User


class UserAuthProvider(SQLModel, table=True):
    __tablename__ = "user_auth_providers"
    __table_args__ = (
        UniqueConstraint("provider", "provider_user_id", name="uq_provider_user"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True, nullable=False)

    provider: str = Field(index=True, nullable=False)        # "email" | "google"
    provider_user_id: str = Field(nullable=False)            # email address or Google sub ID

    access_token: Optional[str] = None                       # for Google
    refresh_token: Optional[str] = None                      # for Google
    token_expires_at: Optional[datetime] = None              # for Google

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": lambda: datetime.now(timezone.utc)}
    )

    # Relationships
    user: Optional["User"] = Relationship(back_populates="auth_providers")