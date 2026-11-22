from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, rate_limit
from app.db.session import get_db
from app.models.user import User
from app.schemas.invitation import InviteRequest, InviteResponse
from app.services.invitation_service import create_invitation

router = APIRouter(tags=["invitations"])


@router.post("/invite", status_code=201, response_model=InviteResponse)
async def invite(
    body: InviteRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InviteResponse:
    await rate_limit(
        f"invite:{current_user.id}:{request.client.host if request.client else 'unknown'}",
        30,
    )()
    result = await create_invitation(
        db,
        inviter=current_user,
        organization_id=body.organization_id,
        email=body.email,
        role=body.role,
    )
    return InviteResponse(
        message="Invitation sent successfully",
        invitation={
            "id": result.invitation.id,
            "email": result.invitation.email,
            "role": result.invitation.role,
            "status": result.invitation.status,
            "expires_at": result.invitation.expires_at,
        },
    )
