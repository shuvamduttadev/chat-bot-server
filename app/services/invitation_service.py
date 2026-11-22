from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import generate_invitation_token, hash_invitation_token, normalize_email
from app.models.organization_invitation import OrganizationInvitation
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.services.email_service import EmailDeliveryError, EmailService
from app.services.errors import ServiceError


@dataclass(frozen=True)
class InvitationResult:
    invitation: OrganizationInvitation


async def create_invitation(
    db: AsyncSession,
    *,
    inviter: User,
    organization_id,
    email: str,
    role: str,
) -> InvitationResult:
    email = normalize_email(email)

    membership_result = await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == inviter.id,
            OrganizationMember.status == "active",
        )
    )
    membership = membership_result.scalar_one_or_none()
    if membership is None:
        raise ServiceError(404, "Organization membership not found")
    if membership.role not in {"owner", "admin"}:
        raise ServiceError(403, "Owner or admin role required")
    if role not in {"admin", "member"}:
        raise ServiceError(400, "Invitation role must be 'admin' or 'member'")

    member_result = await db.execute(
        select(OrganizationMember)
        .join(User, OrganizationMember.user_id == User.id)
        .where(
            OrganizationMember.organization_id == organization_id,
            User.email == email,
            OrganizationMember.status == "active",
        )
    )
    if member_result.scalar_one_or_none() is not None:
        raise ServiceError(409, "User is already an active member of this organization")

    pending_result = await db.execute(
        select(OrganizationInvitation)
        .where(
            OrganizationInvitation.organization_id == organization_id,
            OrganizationInvitation.email == email,
            OrganizationInvitation.status == "pending",
        )
        .order_by(OrganizationInvitation.created_at.desc())
    )
    pending = pending_result.scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if pending is not None:
        if pending.expires_at > now:
            raise ServiceError(409, "A pending invitation already exists for this email")
        pending.status = "expired"

    replacements = await db.execute(
        select(OrganizationInvitation)
        .where(
            OrganizationInvitation.organization_id == organization_id,
            OrganizationInvitation.email == email,
            OrganizationInvitation.status.in_(("revoked", "expired")),
        )
        .order_by(OrganizationInvitation.created_at.desc())
    )
    reusable = replacements.scalars().first()

    raw_token = generate_invitation_token()
    expires_at = now + timedelta(days=7)
    if reusable is not None:
        reusable.email = email
        reusable.role = role
        reusable.token_hash = hash_invitation_token(raw_token)
        reusable.invited_by = inviter.id
        reusable.status = "pending"
        reusable.expires_at = expires_at
        reusable.accepted_at = None
        reusable.revoked_at = None
        invitation = reusable
        db.add(invitation)
    else:
        invitation = OrganizationInvitation(
            organization_id=organization_id,
            email=email,
            role=role,
            token_hash=hash_invitation_token(raw_token),
            invited_by=inviter.id,
            status="pending",
            expires_at=expires_at,
        )
        db.add(invitation)

    await db.flush()
    try:
        await EmailService().send_invitation(email, raw_token)
    except EmailDeliveryError as exc:
        await db.rollback()
        raise ServiceError(502, str(exc))

    await db.commit()
    await db.refresh(invitation)
    return InvitationResult(invitation=invitation)
