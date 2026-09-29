from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import JWT_ACCESS_TOKEN_EXPIRE_MINUTES, JWT_ALGORITHM, JWT_SECRET_KEY
from app.models.user import User
from app.schemas.auth_types import JWTPayload

_GOOGLE_TOKEN_INFO_URL = "https://oauth2.googleapis.com/tokeninfo"
password_hash = PasswordHash.recommended()


def create_access_token(user_id: str, email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": user_id, "email": email, "type": "access", "exp": int(expire.timestamp())}
    jwt_token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return jwt_token


def normalize_email(email: str) -> str:
    return email.strip().lower()


def create_password_hash(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def get_user_by_email(session: Session, email: str) -> Optional[User]:
    statement = select(User).where(User.email == email)
    result = session.scalars(statement).first()
    return result


def verify_access_token(token: str, token_type: str) -> JWTPayload:
    try:
        decoded_payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        validated_payload = JWTPayload.model_validate(decoded_payload)
        if validated_payload.type != token_type:
            raise ValueError("Invalid token type.")
        return validated_payload
    except jwt.ExpiredSignatureError:
        raise ValueError("Token expired.")
    except jwt.InvalidTokenError:
        raise ValueError("Invalid token.")


def create_user(
    session: Session, email: str, password: str, full_name: Optional[str] = None
) -> User:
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
    session.flush()
    from app.models.users_auth_providers import UserAuthProvider

    auth_provider = UserAuthProvider(
        user_id=user.id, provider="email", provider_user_id=str(user.id)
    )
    session.add(auth_provider)
    session.commit()
    return user


def authenticate_user(session: Session, email: str, password: str) -> Optional[User]:
    user = get_user_by_email(session, email)
    if not user or not verify_password(password, user.hashed_password):
        return None
    from app.models.users_auth_providers import UserAuthProvider

    auth_provider = session.scalars(
        select(UserAuthProvider).where(
            UserAuthProvider.user_id == user.id, UserAuthProvider.provider == "email"
        )
    ).first()
    if not auth_provider:
        auth_provider = UserAuthProvider(
            user_id=user.id, provider="email", provider_user_id=str(user.id)
        )
        session.add(auth_provider)
        session.commit()
    return user
