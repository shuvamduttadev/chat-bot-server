import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple, Union

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import WIDGET_JWT_ALGORITHM, WIDGET_SECRET_KEY, WIDGET_TOKEN_EXPIRE_DAYS
from app.models.chatbot_conversations import ChatbotConversation
from app.models.chatbot_widget import ChatbotWidget
from app.models.widget_token_registry import WidgetTokenRegistry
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


def create_widget_token(
    *, widget_id: Union[uuid.UUID, str], chatbot_id: uuid.UUID
) -> tuple[str, int, str]:
    now = _utc_now()
    exp = now + timedelta(days=WIDGET_TOKEN_EXPIRE_DAYS)

    # Generate unique JTI (JWT ID) for token revocation
    jti = secrets.token_urlsafe(48)

    payload = {
        "widget_id": str(widget_id),
        "chatbot_id": str(chatbot_id),
        "token_type": "widget",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }

    token = jwt.encode(payload, WIDGET_SECRET_KEY, algorithm=WIDGET_JWT_ALGORITHM)
    return token, payload["exp"], jti


def verify_widget_token(
    session: Session,
    *,
    token: str,
    expected_chatbot_id: uuid.UUID,
) -> tuple[ChatbotWidget | None, str | None, int | None]:

    try:
        payload = jwt.decode(
            token,
            WIDGET_SECRET_KEY,
            algorithms=[WIDGET_JWT_ALGORITHM],
        )
        token_expired = False

    except jwt.ExpiredSignatureError:
        try:
            payload = jwt.decode(
                token,
                WIDGET_SECRET_KEY,
                algorithms=[WIDGET_JWT_ALGORITHM],
                options={"verify_exp": False},
            )
        except jwt.InvalidTokenError:
            return None, None, None
        token_expired = True

    except jwt.InvalidTokenError:
        return None, None, None

    # Extract claims
    widget_id = payload.get("widget_id")
    chatbot_id = payload.get("chatbot_id")
    token_type = payload.get("token_type")
    token_jti = payload.get("jti")

    if token_type != "widget" or not widget_id or not chatbot_id or not token_jti:
        return None, None, None

    if str(expected_chatbot_id) != str(chatbot_id):
        return None, None, None
        # raise HTTPException(
        #     status_code=status.HTTP_403_FORBIDDEN,
        #     detail="Widget token does not belong to the expected chatbot.",
        # )

    # Check registry (revocation tracking)
    registry = session.scalars(
        select(WidgetTokenRegistry).where(WidgetTokenRegistry.token_jti == token_jti)
    ).first()

    if not registry or registry.revoked:
        return None, None, None

    expires_at = registry.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if token_expired or expires_at <= _utc_now():
        return None, None, None

    # Validate widget UUID
    try:
        widget_uuid = uuid.UUID(widget_id)
    except ValueError, TypeError, AttributeError:
        return None, None, None

    widget = session.get(ChatbotWidget, widget_uuid)
    if not widget or widget.chatbot_id != expected_chatbot_id or registry.widget_id != widget.id:
        return None, None, None

    # Optional: check blocked
    if widget.is_blocked:
        return None, None, None

    # Token verification is read-only; avoid a commit on every widget request.

    return widget, token, int(expires_at.timestamp())


def register_widget(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    ip_address: Optional[str],
    user_agent: Optional[str],
    cookies: dict[str, str],
) -> tuple[ChatbotWidget, str, int, any]:

    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or getattr(chatbot, "deleted_at", None) is not None:
        raise HTTPException(status_code=404, detail="Chatbot not found.")

    if getattr(chatbot, "status", "active") != "active":
        raise HTTPException(status_code=400, detail="Chatbot is not active.")

    token = cookies.get("widget_token") if cookies else None

    if token:
        widget, token, exp = verify_widget_token(
            session,
            token=token,
            expected_chatbot_id=chatbot_id,
        )

        if widget:
            return widget, token, exp, chatbot

        # If verification failed → continue to create new widget

    # 🔹 CREATE NEW WIDGET

    browser, os_name = _parse_user_agent(user_agent or "")

    widget = ChatbotWidget(
        chatbot_id=chatbot_id,
        ip_address=ip_address,
        user_agent=user_agent,
        browser=browser,
        os=os_name,
        created_at=_utc_now(),
        is_blocked=False,
    )

    session.add(widget)
    session.flush()  # Persist widget and token registry in one transaction.

    token, exp, jti = create_widget_token(
        widget_id=widget.id,
        chatbot_id=chatbot_id,
    )

    token_registry = WidgetTokenRegistry(
        widget_id=widget.id,
        token_jti=jti,
        issued_at=_utc_now(),
        expires_at=datetime.fromtimestamp(exp, tz=timezone.utc),
        revoked=False,
    )

    session.add(token_registry)
    session.commit()

    return widget, token, exp, chatbot


def create_conversation_for_widget(
    session: Session,
    *,
    widget_id: uuid.UUID,
    chatbot_id: uuid.UUID,
) -> ChatbotConversation:
    widget = session.get(ChatbotWidget, widget_id)
    if not widget:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found.")

    if widget.is_blocked:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Widget is blocked.")

    if str(widget.chatbot_id) != str(chatbot_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Widget does not belong to the expected chatbot.",
        )

    conversation = ChatbotConversation(
        chatbot_id=chatbot_id,
        widget_id=widget_id,
        status="active",
    )

    session.add(conversation)
    session.commit()
    session.refresh(conversation)

    return conversation


def get_conversations_by_widget(
    session: Session,
    *,
    widget_id: uuid.UUID,
) -> list[ChatbotConversation]:
    statement = select(ChatbotConversation).where(ChatbotConversation.widget_id == widget_id)
    return list(session.scalars(statement))
