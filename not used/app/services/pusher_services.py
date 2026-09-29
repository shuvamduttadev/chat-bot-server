from __future__ import annotations

from typing import Any, Dict, Optional

from app.core.config import (
    PUSHER_APP_ID,
    PUSHER_CLUSTER,
    PUSHER_KEY,
    PUSHER_SECRET,
    PUSHER_SSL,
)


def get_pusher_client():
    try:
        import pusher  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(
            "Missing dependency 'pusher'. Install it (pip install pusher) and restart the server."
        ) from exc

    if not PUSHER_APP_ID or not PUSHER_KEY or not PUSHER_SECRET:
        raise RuntimeError(
            "Pusher env vars are not configured (PUSHER_APP_ID/PUSHER_KEY/PUSHER_SECRET)."
        )

    return pusher.Pusher(
        app_id=PUSHER_APP_ID,
        key=PUSHER_KEY,
        secret=PUSHER_SECRET,
        cluster=PUSHER_CLUSTER or None,
        ssl=PUSHER_SSL,
    )


def pusher_trigger(*, channel: str, event: str, data: Dict[str, Any]) -> None:
    client = get_pusher_client()
    client.trigger(channel, event, data)


def pusher_authenticate(
    *, channel_name: str, socket_id: str, custom_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    client = get_pusher_client()
    if custom_data:
        return client.authenticate(
            channel=channel_name, socket_id=socket_id, custom_data=custom_data
        )
    return client.authenticate(channel=channel_name, socket_id=socket_id)
