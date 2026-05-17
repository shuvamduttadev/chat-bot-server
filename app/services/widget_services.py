import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple, Union

import jwt
from fastapi import HTTPException, status
from sqlmodel import Session

from app.core.config import WIDGET_JWT_ALGORITHM, WIDGET_SECRET_KEY, WIDGET_TOKEN_EXPIRE_DAYS
from app.schemas.chatbot_widget import ChatbotWidget
from app.services.chatbot_services import get_chatbot_by_id


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)



def _parse_user_agent(user_agent: str) -> Tuple[Optional[str], Optional[str]]:
    ua = (user_agent or "").lower()
    if not ua:
        return None, None

    browser: Optional[str] = None
    if "edg/" in ua or "edge/" in ua:
        browser = "Edge"
    elif "chrome/" in ua and "safari/" in ua and "edg/" not in ua:
        browser = "Chrome"
    elif "firefox/" in ua:
        browser = "Firefox"
    elif "safari/" in ua and "chrome/" not in ua:
        browser = "Safari"

    os_name: Optional[str] = None
    if "windows" in ua:
        os_name = "Windows"
    elif "mac os x" in ua or "macintosh" in ua:
        os_name = "macOS"
    elif "android" in ua:
        os_name = "Android"
    elif "iphone" in ua or "ipad" in ua or "ios" in ua:
        os_name = "iOS"
    elif "linux" in ua:
        os_name = "Linux"

    return browser, os_name


def create_widget_token(*, widget_id: Union[uuid.UUID, str], chatbot_id: uuid.UUID) -> tuple[str, int]:
    now = _utc_now()
    exp = now + timedelta(days=WIDGET_TOKEN_EXPIRE_DAYS)

    payload = {
        "widget_id": str(widget_id),
        "chatbot_id": str(chatbot_id),
        "token_type": "widget",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }

    token = jwt.encode(payload, WIDGET_SECRET_KEY, algorithm=WIDGET_JWT_ALGORITHM)
    return token, payload["exp"]


def register_widget(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> tuple[ChatbotWidget, str, int]:
    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or getattr(chatbot, "deleted_at", None) is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chatbot not found.")
    if getattr(chatbot, "status", "active") != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Chatbot is not active.")

    browser, os_name = _parse_user_agent(user_agent or "")

    widget = ChatbotWidget(
        chatbot_id=chatbot_id,
        ip_address=ip_address,
        user_agent=user_agent,
        browser=browser,
        os=os_name,
        last_seen_at=_utc_now(),
        created_at=_utc_now(),
        is_blocked=False,
    )

    session.add(widget)
    session.commit()
    session.refresh(widget)

    token, exp = create_widget_token(widget_id=widget.id, chatbot_id=chatbot_id)
    return widget, token, exp

