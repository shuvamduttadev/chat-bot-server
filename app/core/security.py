import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import (
    ACCESS_JWT_ALGORITHM,
    ACCESS_JWT_AUDIENCE,
    ACCESS_JWT_ISSUER,
    ACCESS_JWT_SECRET,
    ACCESS_TOKEN_TTL_SECONDS,
    WIDGET_JWT_ALGORITHM,
    WIDGET_JWT_SECRET,
    WIDGET_TOKEN_TTL_DAYS,
)

password_hasher = PasswordHasher()


def normalize_email(value: str) -> str:
    return value.strip().lower()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: UUID) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(seconds=ACCESS_TOKEN_TTL_SECONDS),
        "jti": str(uuid4()),
        "typ": "access",
    }
    if ACCESS_JWT_ISSUER:
        payload["iss"] = ACCESS_JWT_ISSUER
    if ACCESS_JWT_AUDIENCE:
        payload["aud"] = ACCESS_JWT_AUDIENCE
    return jwt.encode(payload, ACCESS_JWT_SECRET, algorithm=ACCESS_JWT_ALGORITHM), ACCESS_TOKEN_TTL_SECONDS


def decode_access_token(token: str) -> UUID:
    options = {"require": ["exp", "iat", "sub", "jti"]}
    kwargs: dict[str, object] = {
        "algorithms": [ACCESS_JWT_ALGORITHM],
        "options": options,
    }
    if ACCESS_JWT_ISSUER:
        kwargs["issuer"] = ACCESS_JWT_ISSUER
    if ACCESS_JWT_AUDIENCE:
        kwargs["audience"] = ACCESS_JWT_AUDIENCE
    payload = jwt.decode(token, ACCESS_JWT_SECRET, **kwargs)
    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return UUID(str(payload["sub"]))


def generate_invitation_token() -> str:
    return secrets.token_urlsafe(32)


def hash_invitation_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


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
