"""Publish versioned chat events; subscribers handle delivery to end users."""

import json
import uuid
from datetime import datetime, timezone
from functools import lru_cache

import boto3
from botocore.config import Config

from app.core.config import AWS_SNS_REGION, AWS_SNS_TOPIC_ARN


@lru_cache(maxsize=1)
def get_sns_client():
    return boto3.client(
        "sns",
        region_name=AWS_SNS_REGION,
        config=Config(
            connect_timeout=5, read_timeout=10, retries={"mode": "standard", "max_attempts": 3}
        ),
    )


def publish_chat_event(
    *, chatbot_id, conversation_id, message_id, event: str, sequence: int, data: dict
) -> str:
    if not AWS_SNS_TOPIC_ARN:
        raise RuntimeError("AWS_SNS_TOPIC_ARN is not configured.")
    event_id = str(uuid.uuid4())
    payload = {
        "version": 1,
        "event_id": event_id,
        "event": event,
        "sequence": sequence,
        "chatbot_id": str(chatbot_id),
        "conversation_id": str(conversation_id),
        "message_id": str(message_id),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "data": data,
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # Stay below 256 KiB for compatibility with all subscriber protocols,
    # leaving room for message attributes. Large replies are sent in chunks.
    if len(body.encode("utf-8")) > 240 * 1024:
        raise ValueError("SNS chat event exceeds the supported payload size.")
    request = {
        "TopicArn": AWS_SNS_TOPIC_ARN,
        "Message": body,
        "MessageAttributes": {
            "event": {"DataType": "String", "StringValue": event},
            "chatbot_id": {"DataType": "String", "StringValue": str(chatbot_id)},
            "conversation_id": {"DataType": "String", "StringValue": str(conversation_id)},
        },
    }
    if AWS_SNS_TOPIC_ARN.endswith(".fifo"):
        request.update(MessageGroupId=str(conversation_id), MessageDeduplicationId=event_id)
    return get_sns_client().publish(**request)["MessageId"]
