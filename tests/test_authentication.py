from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_invitation_token,
    hash_invitation_token,
    hash_password,
    verify_password,
)
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.invitation import InviteRequest


def test_password_hash_is_argon2_and_verify_matches():
    password_hash = hash_password("StrongPassword123!")

    assert password_hash.startswith("$argon2")
    assert verify_password(password_hash, "StrongPassword123!")
    assert not verify_password(password_hash, "WrongPassword123!")


def test_access_token_contains_required_claims_and_decodes():
    user_id = uuid4()

    token, expires_in = create_access_token(user_id)
    payload = jwt.decode(
        token,
        options={"verify_signature": False},
    )

    assert payload["sub"] == str(user_id)
    assert payload["jti"]
    assert payload["iat"]
    assert payload["exp"]
    assert expires_in == 900
    assert decode_access_token(token) == user_id


def test_invalid_access_token_is_rejected():
    with pytest.raises(jwt.PyJWTError):
        decode_access_token("not-a-jwt")


def test_register_normalizes_email_and_validates_password():
    body = RegisterRequest(
        full_name="  John Doe ",
        email="  JOHN.DOE@Example.COM ",
        password="StrongPassword123!",
    )

    assert body.full_name == "John Doe"
    assert body.email == "john.doe@example.com"

    with pytest.raises(ValidationError):
        RegisterRequest(email="john@example.com", password="weak")


def test_login_normalizes_email():
    body = LoginRequest(email="  USER@Example.COM ", password="password")

    assert body.email == "user@example.com"


@pytest.mark.parametrize("role", ["owner", "", "viewer"])
def test_invitation_rejects_unsupported_roles(role):
    with pytest.raises(ValidationError):
        InviteRequest(
            organization_id=uuid4(),
            email="jane@example.com",
            role=role,
        )


def test_invitation_token_is_secure_and_only_hash_is_stored():
    raw_token = generate_invitation_token()
    token_hash = hash_invitation_token(raw_token)

    assert raw_token
    assert len(raw_token) >= 32
    assert token_hash != raw_token
    assert len(token_hash) == 64
