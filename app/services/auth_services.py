import base64
import hashlib
import hmac
import json
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import jwt
from jwt.exceptions import InvalidTokenError
import httpx
from sqlmodel import Session, select
from pwdlib import PasswordHash

from app.core.config import (
    EMAIL_FROM,
    FRONTEND_URL,
    GOOGLE_CLIENT_ID,
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_RESET_TOKEN_EXPIRE_MINUTES,
    JWT_SECRET_KEY,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USER,
)
from app.types.auth_types import (
    JWTPayload
)
from app.schemas.user import User

_GOOGLE_TOKEN_INFO_URL = "https://oauth2.googleapis.com/tokeninfo"

password_hash = PasswordHash.recommended()


def create_access_token(user_id: str, email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "email": email,
        "type": "access",
        "exp": int(expire.timestamp()),
    }
    jwt_token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return jwt_token


# def create_password_reset_token(user_id: str, email: str) -> str:
#     expires = datetime.now(timezone.utc) + timedelta(minutes=JWT_RESET_TOKEN_EXPIRE_MINUTES)
#     payload = {
#         "sub": user_id,
#         "email": email,
#         "type": "reset",
#         "exp": int(expires.timestamp()),
#     }
#     return _create_jwt(payload)

def normalize_email(email: str) -> str:
    return email.strip().lower()


def create_password_hash(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def get_user_by_email(session: Session, email: str) -> Optional[User]:
    statement = select(User).where(User.email == email)
    result = session.exec(statement).first()
    return result

def verify_access_token(token: str, token_type: str) -> JWTPayload:
    try:
        decoded_payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

        validated_payload = JWTPayload.model_validate(decoded_payload)

        if validated_payload.type != token_type:
            raise ValueError("Invalid token type.")

        return validated_payload

    except jwt.ExpiredSignatureError:
        raise ValueError("Token expired.")

    except jwt.InvalidTokenError:
        raise ValueError("Invalid token.")

# def get_user_by_id(session: Session, user_id: str) -> Optional[User]:
#     statement = select(User).where(User.id == user_id)
#     return session.exec(statement).first()


def create_user(session: Session, email: str, password: str, full_name: Optional[str] = None) -> User:
    email = email.strip().lower()
    if get_user_by_email(session, email):
        raise ValueError("A user with that email already exists.")
    hashed_password = create_password_hash(password)
    user = User(
        email=email,
        hashed_password=hashed_password,
        full_name=full_name,
        is_active=True,
        is_verified=False,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    from app.schemas.users_auth_providers import UserAuthProvider
    auth_provider = UserAuthProvider(
        user_id=user.id,
        provider="email",
        provider_user_id=str(user.id),
    )
    session.add(auth_provider)
    session.commit()

    return user


# def create_or_get_google_user(session: Session, email: str, full_name: Optional[str] = None) -> User:
#     normalized = _normalize_email(email)
#     user = get_user_by_email(session, normalized)
#     if user:
#         if not user.is_verified:
#             user.is_verified = True
#             session.add(user)
#             session.commit()
#             session.refresh(user)
#         return user

#     password = secrets.token_hex(32)
#     user = User(
#         email=normalized,
#         hashed_password=create_password_hash(password),
#         full_name=full_name,
#         is_active=True,
#         is_verified=True,
#     )
#     session.add(user)
#     session.commit()
#     session.refresh(user)
#     return user


def authenticate_user(session: Session, email: str, password: str) -> Optional[User]:
    user = get_user_by_email(session, email)
    if not user or not verify_password(password, user.hashed_password):
        return None

    from app.schemas.users_auth_providers import UserAuthProvider
    auth_provider = session.exec(
        select(UserAuthProvider).where(
            UserAuthProvider.user_id == user.id,
            UserAuthProvider.provider == "email"
        )
    ).first()
    if not auth_provider:
        auth_provider = UserAuthProvider(
            user_id=user.id,
            provider="email",
            provider_user_id=str(user.id),
        )
        session.add(auth_provider)
        session.commit()

    return user



# def _send_email(recipient: str, subject: str, body: str) -> None:
#     if not SMTP_HOST or not SMTP_USER or not SMTP_PASSWORD:
#         raise RuntimeError("SMTP settings are not configured.")

#     message = (
#         f"From: {EMAIL_FROM}\n"
#         f"To: {recipient}\n"
#         f"Subject: {subject}\n"
#         f"MIME-Version: 1.0\n"
#         f"Content-Type: text/plain; charset=utf-8\n\n"
#         f"{body}"
#     )
#     with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as smtp:
#         smtp.starttls()
#         smtp.login(SMTP_USER, SMTP_PASSWORD)
#         smtp.sendmail(EMAIL_FROM, [recipient], message)


# def send_password_reset_email(email: str, reset_token: str) -> None:
#     reset_link = _build_reset_link(reset_token)
#     body = (
#         "You requested a password reset.\n\n"
#         f"Use the link below to reset your password:\n\n{reset_link}\n\n"
#         "If you did not request this, please ignore this email."
#     )
#     _send_email(email, "Reset your password", body)


# def _build_reset_link(reset_token: str) -> str:
#     if FRONTEND_URL:
#         return f"{FRONTEND_URL.rstrip('/')}/reset-password?token={reset_token}"
#     return reset_token


# async def verify_google_id_token(id_token: str) -> Dict[str, Any]:
#     if not GOOGLE_CLIENT_ID:
#         raise ValueError("Google client ID is not configured.")

#     async with httpx.AsyncClient(timeout=10) as client:
#         response = await client.get(_GOOGLE_TOKEN_INFO_URL, params={"id_token": id_token})
#     if response.status_code != 200:
#         raise ValueError("Invalid Google ID token.")

#     payload = response.json()
#     if payload.get("aud") != GOOGLE_CLIENT_ID:
#         raise ValueError("Google token audience mismatch.")
#     if str(payload.get("email_verified", "false")).lower() not in {"true", "1"}:
#         raise ValueError("Google email is not verified.")
#     return payload
