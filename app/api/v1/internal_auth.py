"""Service to service authentication; public widget tokens terminate at Node."""

import secrets

from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import AI_SERVICE_TOKEN

bearer = HTTPBearer(auto_error=False)


def require_service_token(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer),
) -> None:
    if (
        not AI_SERVICE_TOKEN
        or not credentials
        or not secrets.compare_digest(credentials.credentials, AI_SERVICE_TOKEN)
    ):
        raise HTTPException(status_code=401, detail="Invalid service credentials")
