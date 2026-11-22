from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class InviteRequest(BaseModel):
    organization_id: UUID
    email: str = Field(max_length=255)
    role: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if "@" not in normalized or "." not in normalized.rsplit("@", 1)[-1]:
            raise ValueError("Invalid email address")
        return normalized

    @field_validator("role")
    @classmethod
    def validate_role(cls, value: str) -> str:
        if value not in {"admin", "member"}:
            raise ValueError("Invitation role must be 'admin' or 'member'")
        return value


class InvitationPublic(BaseModel):
    id: UUID
    email: str
    role: str
    status: str
    expires_at: datetime


class InviteResponse(BaseModel):
    message: str
    invitation: InvitationPublic
