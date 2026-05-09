import uuid
from typing import Optional, Annotated

from fastapi import APIRouter, Body, Depends, Form, HTTPException, Query, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.schemas import user
from app.schemas.user import User
from app.services.auth_services import (
    authenticate_user,
    create_access_token,
    # create_or_get_google_user,
    create_password_hash,
    # create_password_reset_token,
    create_user,
    # send_password_reset_email,
    # verify_google_id_token,
    verify_access_token,
)
from app.types.auth_types import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    GoogleLoginRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
    VerifyTokenRequest,
    VerifyTokenResponse,
)

from app.types.api_response_types import ( 
    APIResponse
)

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
        access_token=access_token,
        expires_in_minutes=60,
        user=user_response(user),
    )

# async def _login_payload(
#     email: str = Form(...),
#     password: str = Form(...),
# ) -> LoginRequest:
#     return LoginRequest(email=email, password=password)

# async def _google_login_payload(
#     id_token: str = Form(...),
# ) -> GoogleLoginRequest:
#     return GoogleLoginRequest(id_token=id_token)

# async def _forgot_password_payload(
#     email: str = Form(...),
# ) -> ForgotPasswordRequest:
#     return ForgotPasswordRequest(email=email)

# async def _reset_password_payload(
#     token: str = Form(...),
#     new_password: str = Form(...),
# ) -> ResetPasswordRequest:
#     return ResetPasswordRequest(token=token, new_password=new_password)

# async def _verify_token_payload(
#     token: str = Form(...),
#     token_type: str = Form("access"),
# ) -> VerifyTokenRequest:
#     return VerifyTokenRequest(token=token, token_type=token_type)

@router.post("/register", response_model=APIResponse, status_code=status.HTTP_201_CREATED, response_model_exclude_none=True)
async def register(payload: Annotated[RegisterRequest, Form()],session: Session = Depends(get_session)):
    try:
        user = create_user(session, payload.email, payload.password, payload.full_name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    
    return APIResponse(
        success=True,
        message="User registered successfully",
        data=build_token_response(user),
    )

@router.post("/login", response_model=APIResponse, status_code=status.HTTP_200_OK, response_model_exclude_none=True)
async def login(payload: Annotated[LoginRequest, Form()], session: Session = Depends(get_session)):
    user = authenticate_user(session, payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    
    return APIResponse(
        success=True,
        message="Login successful",
        data=build_token_response(user),
    )

@router.get("/me", response_model=APIResponse, status_code=status.HTTP_200_OK, response_model_exclude_none=True)
async def get_current_user(current_user_id:str = Depends(get_current_user_id), session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.id == current_user_id)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    
    return APIResponse(
        success=True,
        message="Current user retrieved successfully",
        data=user_response(user),
    )

@router.post("/token")
async def token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_session),
):
    user = authenticate_user(session, form_data.username, form_data.password)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    access_token = create_access_token(
        user_id=str(user.id),
        email=user.email
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# @router.post("/login/google", response_model=AuthTokenResponse)
# async def login_google(
#     payload: GoogleLoginRequest = Depends(_google_login_payload),
#     session: Session = Depends(get_session),
# ):
#     try:
#         token_info = await verify_google_id_token(payload.id_token)
#         email = token_info.get("email")
#         full_name = token_info.get("name")
#         if not email:
#             raise HTTPException(
#                 status_code=status.HTTP_400_BAD_REQUEST,
#                 detail="Google token did not contain an email.",
#             )
#         user = create_or_get_google_user(session, email, full_name)
#     except ValueError as exc:
#         raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))
#     return _build_token_response(user)


# @router.post("/forgot-password")
# async def forgot_password(
#     payload: ForgotPasswordRequest = Depends(_forgot_password_payload),
#     session: Session = Depends(get_session),
# ):
#     user = session.exec(select(User).where(User.email == payload.email.lower())).first()
#     if not user:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

#     reset_token = create_password_reset_token(str(user.id), user.email)
#     try:
#         send_password_reset_email(user.email, reset_token)
#     except RuntimeError:
#         return {
#             "detail": "Password reset token created.",
#             "reset_token": reset_token,
#         }

#     return {"detail": "Password reset email sent."}


# @router.post("/reset-password")
# async def reset_password(
#     payload: ResetPasswordRequest = Depends(_reset_password_payload),
#     session: Session = Depends(get_session),
# ):
#     try:
#         token_payload = verify_token(payload.token, "reset")
#     except ValueError as exc:
#         raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

#     user = session.exec(select(User).where(User.id == token_payload.get("sub"))).first()
#     if not user:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

#     user.hashed_password = create_password_hash(payload.new_password)
#     user.is_verified = True
#     session.add(user)
#     session.commit()
#     session.refresh(user)
#     return {"detail": "Password has been reset successfully."}


# @router.post("/verify-token", response_model=VerifyTokenResponse)
# async def verify_token_route(
#     payload: VerifyTokenRequest = Depends(_verify_token_payload),
# ):
#     try:
#         token_payload = verify_token(payload.token, payload.token_type)
#     except ValueError as exc:
#         raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

#     return VerifyTokenResponse(
#         valid=True,
#         token_type=payload.token_type,
#         payload=token_payload,
#     )
