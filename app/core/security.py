from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from app.core.config import WIDGET_JWT_ALGORITHM, WIDGET_JWT_SECRET, WIDGET_TOKEN_TTL_DAYS


@dataclass(frozen=True)
class WidgetTokenClaims:
    widget_id: UUID
    session_id: UUID
    chatbot_id: UUID


def create_widget_token(widget_id: UUID, session_id: UUID, chatbot_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(widget_id),
        "sid": str(session_id),
        "cid": str(chatbot_id),
        "typ": "widget",
        "iat": now,
        "exp": now + timedelta(days=WIDGET_TOKEN_TTL_DAYS),
    }
    return jwt.encode(payload, WIDGET_JWT_SECRET, algorithm=WIDGET_JWT_ALGORITHM)


def decode_widget_token(token: str | None) -> WidgetTokenClaims | None:
    if not token:
        return None
    try:
        payload = jwt.decode(
            token,
            WIDGET_JWT_SECRET,
            algorithms=[WIDGET_JWT_ALGORITHM],
            options={"require": ["exp", "sub", "sid", "cid"]},
        )
        if payload.get("typ") != "widget":
            return None
        return WidgetTokenClaims(
            widget_id=UUID(str(payload["sub"])),
            session_id=UUID(str(payload["sid"])),
            chatbot_id=UUID(str(payload["cid"])),
        )
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return None
