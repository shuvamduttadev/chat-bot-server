from fastapi.testclient import TestClient

from app.db.session import get_session
from app.main import app


def test_register_login_and_me(session):
    app.dependency_overrides[get_session] = lambda: session
    try:
        with TestClient(app) as client:
            payload = {
                "email": "api@example.com",
                "password": "securePassword123",
                "full_name": "API user",
            }
            registered = client.post("/v1/auth/register", data=payload)
            assert registered.status_code == 201, registered.text
            assert "hashed_password" not in registered.text
            token = registered.json()["data"]["access_token"]
            me = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
            assert me.status_code == 200
            assert me.json()["data"]["email"] == payload["email"]
            assert client.post("/v1/auth/register", data=payload).status_code == 400
            assert client.post("/v1/auth/login", data=payload).status_code == 200
            assert (
                client.post(
                    "/v1/auth/login", data={**payload, "password": "wrongpassword"}
                ).status_code
                == 401
            )
    finally:
        app.dependency_overrides.clear()
