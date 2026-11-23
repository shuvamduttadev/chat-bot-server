from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.exceptions import ClientError

from app import config


def put_state(pk: str, sk: str, values: dict[str, Any]) -> bool:
    if not config.AWS_DYNAMODB_TABLE:
        return False
    table = boto3.resource("dynamodb", region_name=config.AWS_REGION).Table(config.AWS_DYNAMODB_TABLE)
    item = {"PK": pk, "SK": sk, "updated_at": datetime.now(timezone.utc).isoformat(), **values}
    table.put_item(Item=item)
    return True


def claim_lease(document_id: str, version_id: str, worker_id: str, job_id: str) -> bool:
    if not config.AWS_DYNAMODB_TABLE:
        return True
    table = boto3.resource("dynamodb", region_name=config.AWS_REGION).Table(config.AWS_DYNAMODB_TABLE)
    now = int(time.time())
    try:
        table.put_item(
            Item={
                "PK": f"DOC#{document_id}#VER#{version_id}",
                "SK": "LEASE",
                "status": "processing",
                "job_id": job_id,
                "worker_id": worker_id,
                "lease_expires_at": now + config.SQS_VISIBILITY_TIMEOUT,
                "ttl": now + 86400,
            },
            ConditionExpression="attribute_not_exists(PK) OR lease_expires_at <= :now",
            ExpressionAttributeValues={":now": now},
        )
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
