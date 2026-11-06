"""Operator-only infrastructure controls."""

from __future__ import annotations

import os
import secrets
import uuid

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.services import deployment

router = APIRouter(tags=["Deployment"])


def require_deploy_token(authorization: str | None = Header(default=None)) -> None:
    token = os.getenv("DEPLOY_ADMIN_TOKEN", "").strip()
    if os.getenv("DEPLOY_API_ENABLED", "").lower() != "true" or not token:
        raise HTTPException(status_code=404, detail="Deployment API is disabled")
    provided = authorization.removeprefix("Bearer ") if authorization else ""
    if (
        not authorization
        or not authorization.startswith("Bearer ")
        or not secrets.compare_digest(provided, token)
    ):
        raise HTTPException(status_code=401, detail="Invalid deployment credentials")


@router.post("/deploy", status_code=202, dependencies=[Depends(require_deploy_token)])
def deploy(request: deployment.DeploymentRequest) -> dict:
    try:
        return deployment.start_job("deploy", request)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/destoy", status_code=202, dependencies=[Depends(require_deploy_token)])
@router.post(
    "/destroy",
    status_code=202,
    dependencies=[Depends(require_deploy_token)],
    include_in_schema=False,
)
def destroy(request: deployment.DestroyRequest) -> dict:
    try:
        return deployment.start_job("destroy", request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/status", dependencies=[Depends(require_deploy_token)])
@router.get(
    "/infrastructure/status", dependencies=[Depends(require_deploy_token)], include_in_schema=False
)
def status(job_id: uuid.UUID | None = None) -> dict:
    try:
        return deployment.status(str(job_id) if job_id else None)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/infrastructure", dependencies=[Depends(require_deploy_token)])
def infrastructure(
    stack: str = Query(default="chatbot-ai", pattern=r"^[a-z][a-z0-9-]{2,40}$"),
    region: str = Query(default="ap-south-1", pattern=r"^[a-z]{2}-[a-z]+-\d+$"),
) -> dict:
    try:
        return deployment.infrastructure(stack, region)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ClientError, BotoCoreError) as exc:
        raise HTTPException(status_code=502, detail="Unable to read infrastructure") from exc
