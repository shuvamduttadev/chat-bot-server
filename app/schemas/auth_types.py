import uuid
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class UserResponse(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: Optional[str] = None
    is_active: bool
    is_verified: bool


class JWTPayload(BaseModel):
    sub: str
    email: EmailStr
    type: Literal["access", "refresh"]
    exp: int


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


class RegisterRequest(BaseModel):
    email: EmailStr = Field(..., json_schema_extra={"example": "user@example.com"})
    password: str = Field(..., min_length=8, json_schema_extra={"example": "strongpassword123"})
    full_name: Optional[str] = Field(None, json_schema_extra={"example": "Shuvam Dutta"})


class LoginRequest(BaseModel):
    email: EmailStr = Field(..., json_schema_extra={"example": "user@example.com"})
    password: str = Field(..., min_length=8, json_schema_extra={"example": "strongpassword123"})


class GoogleLoginRequest(BaseModel):
    id_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class VerifyTokenRequest(BaseModel):
    token: str
    token_type: Optional[str] = "access"


class VerifyTokenResponse(BaseModel):
    valid: bool
    token_type: str
    payload: dict
