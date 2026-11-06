"""Operate the CloudFormation stack and expose deployment progress."""

from __future__ import annotations

import base64
import subprocess
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import BaseModel, Field

from app.core.logger import logger

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "deployment" / "infrastructure.yaml"
_STATE_LOCK = threading.Lock()
_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="deployment")
_JOBS: dict[str, dict] = {}
_LATEST_JOB: str | None = None
_ACTIVE_JOB: str | None = None
Progress = Callable[[str, int], None]


class DeploymentRequest(BaseModel):
    stack: str = Field(default="chatbot-ai", pattern=r"^[a-z][a-z0-9-]{2,40}$")
    project: str = Field(default="chatbot-ai", pattern=r"^[a-z][a-z0-9-]{2,17}$")
    region: str = Field(default="ap-south-1", pattern=r"^[a-z]{2}-[a-z]+-\d+$")
    chat_model: str = "google.gemma-4-31b"
    chat_region: str = Field(default="us-east-1", pattern=r"^[a-z]{2}-[a-z]+-\d+$")
    embedding_model: str = "amazon.titan-embed-text-v2:0"
    api_count: int = Field(default=2, ge=1, le=100)
    worker_count: int = Field(default=1, ge=1, le=100)


class DestroyRequest(BaseModel):
    stack: str = Field(default="chatbot-ai", pattern=r"^[a-z][a-z0-9-]{2,40}$")
    region: str = Field(default="ap-south-1", pattern=r"^[a-z]{2}-[a-z]+-\d+$")
    confirm: str


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _update_job(job_id: str, **fields: object) -> None:
    with _STATE_LOCK:
        _JOBS[job_id].update(fields)
        _JOBS[job_id]["updated_at"] = _timestamp()


def _run_job(job_id: str, operation: str, request: DeploymentRequest | DestroyRequest) -> None:
    global _ACTIVE_JOB
    _update_job(job_id, status="running", step="starting", progress_percent=1)

    def progress(step: str, percent: int) -> None:
        _update_job(job_id, step=step, progress_percent=percent)

    try:
        result = deploy(request, progress) if operation == "deploy" else destroy(request, progress)
    except Exception as exc:
        logger.exception("%s failed for stack %s", operation, request.stack)
        _update_job(job_id, status="failed", step="failed", error=str(exc))
    else:
        _update_job(
            job_id, status="succeeded", step="complete", progress_percent=100, result=result
        )
    finally:
        with _STATE_LOCK:
            _ACTIVE_JOB = None


def start_job(operation: str, request: DeploymentRequest | DestroyRequest) -> dict:
    global _ACTIVE_JOB, _LATEST_JOB
    if operation == "destroy" and isinstance(request, DestroyRequest):
        if request.confirm != request.stack:
            raise ValueError("confirm must exactly match the stack name")
    with _STATE_LOCK:
        if _ACTIVE_JOB is not None:
            raise RuntimeError("Another deployment operation is running")
        job_id = str(uuid.uuid4())
        now = _timestamp()
        job = {
            "job_id": job_id,
            "operation": operation,
            "stack": request.stack,
            "region": request.region,
            "status": "queued",
            "step": "queued",
            "progress_percent": 0,
            "created_at": now,
            "updated_at": now,
            "error": None,
            "result": None,
        }
        _JOBS[job_id] = job
        _ACTIVE_JOB = job_id
        _LATEST_JOB = job_id
    try:
        _EXECUTOR.submit(_run_job, job_id, operation, request)
    except RuntimeError:
        with _STATE_LOCK:
            _ACTIVE_JOB = None
            _JOBS.pop(job_id, None)
        raise
    return dict(job)


def status(job_id: str | None = None) -> dict:
    with _STATE_LOCK:
        selected = job_id or _LATEST_JOB
        if selected is None:
            return {"status": "idle"}
        if selected not in _JOBS:
            raise LookupError("Deployment job not found")
        snapshot = dict(_JOBS[selected])
    if snapshot["status"] == "running" and snapshot["step"] in {
        "applying_stack",
        "deleting_stack",
    }:
        try:
            cf = boto3.client("cloudformation", region_name=snapshot["region"])
            stack = cf.describe_stacks(StackName=snapshot["stack"])["Stacks"][0]
            snapshot["cloudformation_status"] = stack["StackStatus"]
            snapshot["cloudformation_status_reason"] = stack.get("StackStatusReason")
        except BotoCoreError, ClientError:
            pass
    return snapshot


def _run_docker(*args: str, input_text: str | None = None) -> None:
    try:
        subprocess.run(
            ["docker", *args],
            cwd=ROOT,
            input=input_text,
            text=True,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        logger.exception("Docker command failed: %s", args[0])
        raise RuntimeError(f"Docker {args[0]} failed") from exc


def _image_uri(session: boto3.Session, stack: str, region: str) -> str:
    account = session.client("sts").get_caller_identity()["Account"]
    registry = f"{account}.dkr.ecr.{region}.amazonaws.com"
    tag = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    return f"{registry}/{stack}-ai:{tag}"


def _publish_image(session: boto3.Session, stack: str, image_uri: str, progress: Progress) -> None:
    ecr = session.client("ecr")
    try:
        ecr.create_repository(
            repositoryName=f"{stack}-ai", imageScanningConfiguration={"scanOnPush": True}
        )
    except ecr.exceptions.RepositoryAlreadyExistsException:
        pass
    auth_data = ecr.get_authorization_token()["authorizationData"][0]
    password = base64.b64decode(auth_data["authorizationToken"]).decode().split(":", 1)[1]
    registry = image_uri.split("/", 1)[0]
    _run_docker(
        "login", "--username", "AWS", "--password-stdin", registry, input_text=password + "\n"
    )
    progress("building_image", 25)
    _run_docker("build", "-f", "deployment/Dockerfile", "-t", image_uri, ".")
    progress("pushing_image", 45)
    _run_docker("push", image_uri)


def _outputs(stack: str, region: str) -> dict[str, str]:
    client = boto3.client("cloudformation", region_name=region)
    description = client.describe_stacks(StackName=stack)["Stacks"][0]
    return {item["OutputKey"]: item["OutputValue"] for item in description.get("Outputs", [])}


def _apply_stack(cf, stack: str, template_body: str, parameters: dict[str, str]) -> None:
    try:
        cf.describe_stacks(StackName=stack)
        exists = True
    except ClientError as exc:
        if "does not exist" not in str(exc):
            raise
        exists = False
    options = {
        "StackName": stack,
        "TemplateBody": template_body,
        "Parameters": [
            {"ParameterKey": key, "ParameterValue": value} for key, value in parameters.items()
        ],
        "Capabilities": ["CAPABILITY_IAM"],
    }
    if exists:
        try:
            cf.update_stack(**options)
        except ClientError as exc:
            if "No updates are to be performed" not in str(exc):
                raise
        else:
            cf.get_waiter("stack_update_complete").wait(StackName=stack)
    else:
        cf.create_stack(**options)
        cf.get_waiter("stack_create_complete").wait(StackName=stack)


def deploy(request: DeploymentRequest, progress: Progress) -> dict:
    progress("validating_template", 5)
    template_body = TEMPLATE.read_text(encoding="utf-8")
    if len(template_body.encode("utf-8")) > 51_200:
        raise RuntimeError("Infrastructure template exceeds CloudFormation's inline size limit")
    session = boto3.Session(region_name=request.region)
    cf = session.client("cloudformation")
    cf.validate_template(TemplateBody=template_body)
    image_uri = _image_uri(session, request.stack, request.region)
    parameters = {
        "ProjectName": request.project,
        "ImageUri": image_uri,
        "ApiDesiredCount": str(request.api_count),
        "WorkerDesiredCount": str(request.worker_count),
        "ChatModelId": request.chat_model,
        "ChatModelRegion": request.chat_region,
        "EmbeddingModelId": request.embedding_model,
    }
    progress("publishing_image", 15)
    _publish_image(session, request.stack, image_uri, progress)
    progress("applying_stack", 60)
    _apply_stack(cf, request.stack, template_body, parameters)
    progress("reading_outputs", 95)
    return {"stack": request.stack, "outputs": _outputs(request.stack, request.region)}


def _empty_bucket(bucket: str, region: str) -> None:
    s3 = boto3.resource("s3", region_name=region)
    s3.Bucket(bucket).object_versions.delete()
    client = s3.meta.client
    for page in client.get_paginator("list_multipart_uploads").paginate(Bucket=bucket):
        for upload in page.get("Uploads", []):
            client.abort_multipart_upload(
                Bucket=bucket, Key=upload["Key"], UploadId=upload["UploadId"]
            )


def destroy(request: DestroyRequest, progress: Progress) -> dict:
    progress("reading_stack", 5)
    session = boto3.Session(region_name=request.region)
    cf = session.client("cloudformation")
    outputs = _outputs(request.stack, request.region)
    progress("emptying_documents_bucket", 20)
    _empty_bucket(outputs["DocumentsBucketName"], request.region)
    progress("deleting_stack", 50)
    cf.delete_stack(StackName=request.stack)
    cf.get_waiter("stack_delete_complete").wait(StackName=request.stack)
    progress("deleting_image_repository", 90)
    ecr = session.client("ecr")
    try:
        ecr.delete_repository(repositoryName=f"{request.stack}-ai", force=True)
    except ecr.exceptions.RepositoryNotFoundException:
        pass
    return {"stack": request.stack}


def infrastructure(stack: str, region: str) -> dict:
    cf = boto3.client("cloudformation", region_name=region)
    try:
        description = cf.describe_stacks(StackName=stack)["Stacks"][0]
    except ClientError as exc:
        if "does not exist" in str(exc):
            raise LookupError("Infrastructure stack not found") from exc
        raise
    resources = []
    for page in cf.get_paginator("list_stack_resources").paginate(StackName=stack):
        for item in page.get("StackResourceSummaries", []):
            resources.append(
                {
                    "logical_id": item["LogicalResourceId"],
                    "physical_id": item.get("PhysicalResourceId"),
                    "type": item["ResourceType"],
                    "status": item["ResourceStatus"],
                }
            )
    return {
        "stack": stack,
        "region": region,
        "stack_status": description["StackStatus"],
        "outputs": {
            item["OutputKey"]: item["OutputValue"] for item in description.get("Outputs", [])
        },
        "resources": resources,
    }
