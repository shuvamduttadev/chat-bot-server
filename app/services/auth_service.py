import re
import secrets
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    hash_password,
    normalize_email,
    verify_password,
)
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.services.email_service import EmailService
from app.services.errors import ServiceError


@dataclass(frozen=True)
class RegistrationResult:
    user: User
    organization: Organization


@dataclass(frozen=True)
class LoginResult:
    user: User
    access_token: str
    expires_in: int


def _slugify(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")[:240] or "workspace"


def _workspace_name(full_name: str | None) -> str:
    if full_name:
        return f"{full_name}'s Workspace"
    return "My Workspace"


async def register_user(
    db: AsyncSession,
    *,
    full_name: str | None,
    email: str,
    password: str,
) -> RegistrationResult:
    email = normalize_email(email)
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise ServiceError(409, "An account with this email already exists")

    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        email_verified=False,
        status="active",
    )
    db.add(user)
    await db.flush()

    base_slug = _slugify(full_name or "My") + "-workspace"
    organization = None
    for attempt in range(10):
        candidate = base_slug
        if attempt:
            candidate = f"{base_slug}-{secrets.token_hex(3)}"
        organization = Organization(
            name=_workspace_name(full_name),
            slug=candidate,
            created_by=user.id,
            status="active",
        )
        try:
            async with db.begin_nested():
                db.add(organization)
                await db.flush()
            break
        except IntegrityError:
            organization = None

    if organization is None:
        raise ServiceError(500, "Unable to create organization")

    membership = OrganizationMember(
        organization_id=organization.id,
        user_id=user.id,
        role="owner",
        status="active",
    )
    db.add(membership)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ServiceError(409, "Account registration conflicted with existing data")

    await db.refresh(user)
    await db.refresh(organization)

    try:
        await EmailService().send_verification(email)
    except Exception:
        pass
    return RegistrationResult(user=user, organization=organization)


async def login_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
) -> LoginResult:
    email = normalize_email(email)
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(user.password_hash, password):
        raise ServiceError(401, "Invalid email or password")
    if user.status != "active":
        raise ServiceError(403, "Account is not active")

    token, expires_in = create_access_token(user.id)
    return LoginResult(user=user, access_token=token, expires_in=expires_in)
