from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Optional

try:
    import redis  # type: ignore
except ModuleNotFoundError:  # pragma: no cover
    redis = None  # type: ignore

from app.core.config import REDIS_URL

DEFAULT_QUEUE_KEY = "rag:ingestion:queue"
DEFAULT_PROCESSING_KEY = "rag:ingestion:processing"


@dataclass(frozen=True)
class QueueItem:
    raw: str
    payload: dict[str, Any]


@lru_cache(maxsize=1)
def get_redis():
    if not REDIS_URL:
        raise RuntimeError("REDIS_URL is not configured.")
    if redis is None:
        raise RuntimeError("redis package is not installed (pip install redis).")
    return redis.from_url(REDIS_URL, decode_responses=True)


def enqueue_job(payload: dict[str, Any], *, queue_key: str = DEFAULT_QUEUE_KEY) -> None:
    r = get_redis()
    r.lpush(queue_key, json.dumps(payload, separators=(",", ":")))


def reserve_job(
    *,
    queue_key: str = DEFAULT_QUEUE_KEY,
    processing_key: str = DEFAULT_PROCESSING_KEY,
    timeout_s: int = 10,
) -> Optional[QueueItem]:
    r = get_redis()
    raw = r.brpoplpush(queue_key, processing_key, timeout=timeout_s)
    if not raw:
        return None
    return QueueItem(raw=raw, payload=json.loads(raw))


def ack_job(
    item: QueueItem,
    *,
    processing_key: str = DEFAULT_PROCESSING_KEY,
) -> None:
    r = get_redis()
    # remove exactly one matching entry (most recent)
    r.lrem(processing_key, count=1, value=item.raw)


def requeue_job(
    item: QueueItem,
    *,
    queue_key: str = DEFAULT_QUEUE_KEY,
    processing_key: str = DEFAULT_PROCESSING_KEY,
) -> None:
    r = get_redis()
    # best-effort: remove from processing and put back on queue
    pipe = r.pipeline()
    pipe.lrem(processing_key, count=1, value=item.raw)
    pipe.lpush(queue_key, item.raw)
    pipe.execute()
