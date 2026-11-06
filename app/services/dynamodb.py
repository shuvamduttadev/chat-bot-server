"""Single-table DynamoDB storage for chatbot state and chat history.

PK is BOT#<uuid>; SK is CONFIG, FILE#<uuid>, JOB#<uuid>,
CHUNK#<vector id>, MESSAGE#<conversation id>#<timestamp>#<uuid>, or ANALYTICS.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key

from app.core.config import AWS_REGION, DYNAMODB_TABLE


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def partition(chatbot_id: uuid.UUID) -> str:
    return f"BOT#{chatbot_id}"


@lru_cache(maxsize=1)
def table():
    if not DYNAMODB_TABLE:
        raise RuntimeError("DYNAMODB_TABLE is not configured")
    return boto3.resource("dynamodb", region_name=AWS_REGION).Table(DYNAMODB_TABLE)


def get(chatbot_id: uuid.UUID, key: str) -> dict[str, Any] | None:
    return table().get_item(Key={"pk": partition(chatbot_id), "sk": key}, ConsistentRead=True).get("Item")


def put(chatbot_id: uuid.UUID, key: str, values: dict[str, Any], *, new: bool = False) -> None:
    item = {"pk": partition(chatbot_id), "sk": key, **values}
    kwargs = {"ConditionExpression": "attribute_not_exists(pk)"} if new else {}
    table().put_item(Item=item, **kwargs)


def update(chatbot_id: uuid.UUID, key: str, values: dict[str, Any], *, exists: bool = True) -> None:
    if not values:
        return
    names = {f"#n{i}": name for i, name in enumerate(values)}
    params = {f":v{i}": value for i, value in enumerate(values.values())}
    expression = "SET " + ", ".join(f"#n{i} = :v{i}" for i in range(len(values)))
    kwargs = {"ConditionExpression": "attribute_exists(pk)"} if exists else {}
    table().update_item(
        Key={"pk": partition(chatbot_id), "sk": key},
        UpdateExpression=expression,
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=params,
        **kwargs,
    )


def query(chatbot_id: uuid.UUID, prefix: str, *, limit: int | None = None, reverse: bool = False) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    kwargs: dict[str, Any] = {
        "KeyConditionExpression": Key("pk").eq(partition(chatbot_id)) & Key("sk").begins_with(prefix),
        "ScanIndexForward": not reverse,
    }
    while True:
        if limit is not None:
            kwargs["Limit"] = max(1, limit - len(items))
        response = table().query(**kwargs)
        items.extend(response.get("Items", []))
        if not response.get("LastEvaluatedKey") or (limit is not None and len(items) >= limit):
            return items
        kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]


def chatbot(chatbot_id: uuid.UUID) -> dict[str, Any] | None:
    item = get(chatbot_id, "CONFIG")
    return item if item and item.get("status") == "active" and not item.get("deleted_at") else None


def save_message(chatbot_id: uuid.UUID, conversation_id: uuid.UUID, role: str, content: str) -> None:
    message_id = uuid.uuid4()
    put(chatbot_id, f"MESSAGE#{conversation_id}#{now()}#{message_id}", {
        "conversation_id": str(conversation_id), "role": role, "content": content,
    }, new=True)


def conversation(chatbot_id: uuid.UUID, conversation_id: uuid.UUID, limit: int = 20) -> list[dict[str, Any]]:
    items = query(chatbot_id, f"MESSAGE#{conversation_id}#", limit=limit, reverse=True)
    return [{"role": item["role"], "content": item["content"]} for item in reversed(items)]


def record_chat(chatbot_id: uuid.UUID) -> None:
    table().update_item(
        Key={"pk": partition(chatbot_id), "sk": "ANALYTICS"},
        UpdateExpression="ADD #count :one SET #updated = :time",
        ExpressionAttributeNames={"#count": "chat_count", "#updated": "updated_at"},
        ExpressionAttributeValues={":one": Decimal(1), ":time": now()},
    )
