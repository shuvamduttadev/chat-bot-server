import time
from collections import defaultdict
from threading import Lock

import jwt
from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.organization_member import OrganizationMember
from app.models.user import User

access_bearer = HTTPBearer(auto_error=False)
_rate_windows: dict[str, list[float]] = defaultdict(list)
_rate_lock = Lock()


def rate_limit(key: str, limit: int, window_seconds: int = 60):
    async def dependency() -> None:
        now = time.monotonic()
        with _rate_lock:
            events = _rate_windows[key]
            events[:] = [timestamp for timestamp in events if now - timestamp < window_seconds]
            if len(events) >= limit:
                raise HTTPException(
                    status_code=429,
                    detail={"code": "RATE_LIMITED", "message": "Too many requests"},
                )
            events.append(now)

    return dependency


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(access_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "Authentication required"})
    try:
        user_id = decode_access_token(credentials.credentials)
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail={"code": "INVALID_TOKEN", "message": "Invalid or expired access token"})

    user = await db.get(User, user_id)
    if user is None or user.status != "active":
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "Account is not active"})
    return user


async def get_active_membership(
    user: User,
    organization_id,
    db: AsyncSession,
) -> OrganizationMember:
    result = await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.status == "active",
        )
    )
    membership = result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "ORGANIZATION_NOT_FOUND", "message": "Organization membership not found"},
        )
    if membership.role not in {"owner", "admin"}:
        raise HTTPException(
            status_code=403,
            detail={"code": "FORBIDDEN", "message": "Owner or admin role required"},
        )
    return membership
