import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple, Union

import jwt
from fastapi import HTTPException, status
from sqlmodel import Session, select

from app.core.config import WIDGET_JWT_ALGORITHM, WIDGET_SECRET_KEY, WIDGET_TOKEN_EXPIRE_DAYS
from app.schemas.chatbot_widget import ChatbotWidget
from app.schemas.chatbot_widget_token_registry import WidgetTokenRegistry
from app.schemas.chatbot_conversations import ChatbotConversation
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


def create_widget_token(*, widget_id: Union[uuid.UUID, str], chatbot_id: uuid.UUID) -> tuple[str, int, str]:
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
) -> tuple[Optional[uuid.UUID], bool]:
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
            return None, False
        token_expired = True
    except jwt.InvalidTokenError:
        return None, False

    widget_id = payload.get("widget_id")
    chatbot_id = payload.get("chatbot_id")
    token_type = payload.get("token_type")
    token_jti = payload.get("jti")

    if token_type != "widget" or not widget_id or not chatbot_id or not token_jti:
        return None, False

    if str(expected_chatbot_id) != str(chatbot_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Widget token does not belong to the expected chatbot.",
        )

    registry = session.exec(
        select(WidgetTokenRegistry).where(WidgetTokenRegistry.token_jti == token_jti)
    ).first()

    if not registry or registry.revoked:
        try:
            return uuid.UUID(widget_id), False
        except ValueError:
            return None, False

    expires_at = registry.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    
    if token_expired or expires_at <= _utc_now():
        try:
            return uuid.UUID(widget_id), False
        except ValueError:
            return None, False

    try:
        widget_uuid = uuid.UUID(widget_id)
    except ValueError:
        return None, False

    widget = session.get(ChatbotWidget, widget_uuid)
    if not widget:
        return widget_uuid, False

    widget.last_seen_at = _utc_now()
    session.add(widget)
    session.commit()

    return widget_uuid, True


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

    token, exp, jti = create_widget_token(widget_id=widget.id, chatbot_id=chatbot_id)
    
    # Store token JTI in registry for revocation tracking
    now = _utc_now()
    exp_dt = datetime.fromtimestamp(exp, tz=timezone.utc)
    
    token_registry = WidgetTokenRegistry(
        widget_id=widget.id,
        token_jti=jti,
        issued_at=now,
        expires_at=exp_dt,
        revoked=False,
    )
    session.add(token_registry)
    session.commit()
    
    return widget, token, exp


CONVERSATION_TOKEN_EXPIRE_MINUTES = 60


def create_conversation_token(*, conversation_id: uuid.UUID, widget_id: uuid.UUID) -> tuple[str, int]:
    now = _utc_now()
    exp = now + timedelta(minutes=CONVERSATION_TOKEN_EXPIRE_MINUTES)
    
    payload = {
        "conversation_id": str(conversation_id),
        "widget_id": str(widget_id),
        "token_type": "conversation",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    
    token = jwt.encode(payload, WIDGET_SECRET_KEY, algorithm=WIDGET_JWT_ALGORITHM)
    return token, payload["exp"]


def create_conversation_for_widget(
    session: Session,
    *,
    widget_id: uuid.UUID,
    chatbot_id: uuid.UUID,
) -> tuple[ChatbotConversation, str, int]:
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
    
    token, exp = create_conversation_token(conversation_id=conversation.id, widget_id=widget_id)
    
    return conversation, token, exp


def get_conversations_by_widget(
    session: Session,
    *,
    widget_id: uuid.UUID,
) -> list[ChatbotConversation]:
    statement = select(ChatbotConversation).where(ChatbotConversation.widget_id == widget_id)
    return list(session.exec(statement))

