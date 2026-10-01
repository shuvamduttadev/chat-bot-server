"""SQS ingestion queue; visibility timeout must exceed one processing attempt."""

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import boto3

from app.core.config import AWS_REGION, AWS_SQS_QUEUE_URL


@dataclass(frozen=True)
class QueueItem:
    receipt_handle: str
    payload: dict[str, Any]


@lru_cache(maxsize=1)
def _client():
    return boto3.client("sqs", region_name=AWS_REGION)


def _url() -> str:
    if not AWS_SQS_QUEUE_URL:
        raise RuntimeError("AWS_SQS_QUEUE_URL is not configured")
    return AWS_SQS_QUEUE_URL


def enqueue_job(payload: dict[str, Any]) -> None:
    _client().send_message(QueueUrl=_url(), MessageBody=json.dumps(payload))


def reserve_job(*, timeout_s: int = 10) -> QueueItem | None:
    response = _client().receive_message(
        QueueUrl=_url(), MaxNumberOfMessages=1, WaitTimeSeconds=min(timeout_s, 20)
    )
    messages = response.get("Messages", [])
    if not messages:
        return None
    message = messages[0]
    return QueueItem(receipt_handle=message["ReceiptHandle"], payload=json.loads(message["Body"]))


def ack_job(item: QueueItem) -> None:
    _client().delete_message(QueueUrl=_url(), ReceiptHandle=item.receipt_handle)


def requeue_job(item: QueueItem) -> None:
    _client().change_message_visibility(
        QueueUrl=_url(), ReceiptHandle=item.receipt_handle, VisibilityTimeout=0
    )
