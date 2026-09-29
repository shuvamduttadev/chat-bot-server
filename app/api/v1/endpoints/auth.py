from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.models.user import User
from app.schemas.api_response_types import APIResponse
from app.schemas.auth_types import AuthTokenResponse, LoginRequest, RegisterRequest, UserResponse
from app.services.auth_services import authenticate_user, create_access_token, create_user

router = APIRouter(prefix="/auth", tags=["auth"])


def user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
    )


def build_token_response(user: User) -> AuthTokenResponse:
    access_token = create_access_token(str(user.id), user.email)
    return AuthTokenResponse(
        access_token=access_token, expires_in_minutes=60, user=user_response(user)
    )


@router.post(
    "/register",
    response_model=APIResponse,
    status_code=status.HTTP_201_CREATED,
    response_model_exclude_none=True,
)
def register(payload: Annotated[RegisterRequest, Form()], session: Session = Depends(get_session)):
    try:
        user = create_user(session, payload.email, payload.password, payload.full_name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return APIResponse(
        success=True, message="User registered successfully", data=build_token_response(user)
    )


@router.post(
    "/login",
    response_model=APIResponse,
    status_code=status.HTTP_200_OK,
    response_model_exclude_none=True,
)
def login(payload: Annotated[LoginRequest, Form()], session: Session = Depends(get_session)):
    user = authenticate_user(session, payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password."
        )
    return APIResponse(success=True, message="Login successful", data=build_token_response(user))


@router.get(
    "/me",
    response_model=APIResponse,
    status_code=status.HTTP_200_OK,
    response_model_exclude_none=True,
)
def get_current_user(
    current_user_id: str = Depends(get_current_user_id), session: Session = Depends(get_session)
):
    user = session.scalars(select(User).where(User.id == current_user_id)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return APIResponse(
        success=True, message="Current user retrieved successfully", data=user_response(user)
    )


@router.post("/token")
def token(
    form_data: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)
):
    user = authenticate_user(session, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password."
        )
    access_token = create_access_token(user_id=str(user.id), email=user.email)
    return {"access_token": access_token, "token_type": "bearer"}
