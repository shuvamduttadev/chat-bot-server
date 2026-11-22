from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import rate_limit
from app.db.session import get_db
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
)
from app.services.auth_service import login_user, register_user

router = APIRouter(tags=["authentication"])


@router.post("/register", status_code=201, response_model=RegisterResponse)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> RegisterResponse:
    await rate_limit(f"register:{request.client.host if request.client else 'unknown'}", 10)()
    result = await register_user(
        db,
        full_name=body.full_name,
        email=body.email,
        password=body.password,
    )
    return RegisterResponse(
        message="Registration successful",
        user={
            "id": result.user.id,
            "full_name": result.user.full_name,
            "email": result.user.email,
            "email_verified": result.user.email_verified,
        },
        organization={
            "id": result.organization.id,
            "name": result.organization.name,
            "slug": result.organization.slug,
            "role": "owner",
        },
    )


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> LoginResponse:
    await rate_limit(f"login:{body.email}", 10)()
    result = await login_user(db, email=body.email, password=body.password)
    return LoginResponse(
        message="Login successful",
        access_token=result.access_token,
        token_type="bearer",
        expires_in=result.expires_in,
        user={
            "id": result.user.id,
            "full_name": result.user.full_name,
            "email": result.user.email,
            "email_verified": result.user.email_verified,
        },
    )
