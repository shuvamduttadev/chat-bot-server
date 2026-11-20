from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import (
    ENVIRONMENT,
    MAX_HISTORY_MESSAGES,
    SESSION_IDLE_TIMEOUT_MINUTES,
)
from app.core.security import create_widget_token, decode_widget_token
from app.models.agent_conversation import AgentConversation
from app.models.agent_session import AgentSession
from app.models.agent_widget import AgentWidget
from app.models.chatbot import Chatbot
from app.services.domain_validation import is_origin_allowed


@dataclass(frozen=True)
class MountResult:
    chatbot: Chatbot
    widget: AgentWidget
    session: AgentSession
    messages: list[AgentConversation]
    is_new_session: bool
    is_returning_visitor: bool
    jwt_token: str


async def mount_widget(
    db: AsyncSession,
    chatbot_id: UUID,
    parent_origin: str | None,
    user_agent: str | None,
    token: str | None,
) -> MountResult:
    chatbot = (
        await db.execute(select(Chatbot).where(Chatbot.id == chatbot_id, Chatbot.status == "active"))
    ).scalar_one_or_none()
    if chatbot is None:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    if not is_origin_allowed(parent_origin, chatbot.allowed_domains, ENVIRONMENT):
        raise HTTPException(status_code=403, detail="Embedding domain not allowed")

    now = datetime.now(timezone.utc)
    claims = decode_widget_token(token)
    widget: AgentWidget | None = None
    session: AgentSession | None = None
    messages: list[AgentConversation] = []
    is_new_session = False
    is_returning_visitor = False

    if claims is not None and claims.chatbot_id == chatbot_id:
        widget = (
            await db.execute(
                select(AgentWidget).where(
                    AgentWidget.id == claims.widget_id,
                    AgentWidget.chatbot_id == chatbot_id,
                )
            )
        ).scalar_one_or_none()

    if widget is None:
        widget = AgentWidget(
            chatbot_id=chatbot_id,
            first_parent_origin=parent_origin,
            user_agent=user_agent,
        )
        db.add(widget)
        await db.flush()
        session = AgentSession(
            widget_id=widget.id,
            chatbot_id=chatbot_id,
            status="active",
            last_activity_at=now,
            expires_at=now + timedelta(minutes=SESSION_IDLE_TIMEOUT_MINUTES),
        )
        db.add(session)
        await db.flush()
        is_new_session = True
        is_returning_visitor = False
    else:
        widget.last_seen_at = now
        is_returning_visitor = True
        if claims is not None:
            session = (
                await db.execute(
                    select(AgentSession).where(
                        AgentSession.id == claims.session_id,
                        AgentSession.widget_id == widget.id,
                        AgentSession.chatbot_id == chatbot_id,
                    )
                )
            ).scalar_one_or_none()

        if (
            session is not None
            and session.status == "active"
            and session.expires_at > now
        ):
            session.last_activity_at = now
            session.expires_at = now + timedelta(minutes=SESSION_IDLE_TIMEOUT_MINUTES)
            is_new_session = False
            messages = list(
                (
                    await db.execute(
                        select(AgentConversation)
                        .where(
                            AgentConversation.session_id == session.id,
                            AgentConversation.chatbot_id == chatbot_id,
                            AgentConversation.role.in_(("user", "assistant")),
                        )
                        .order_by(AgentConversation.seq.desc())
                        .limit(MAX_HISTORY_MESSAGES)
                    )
                )
                .scalars()
                .all()
            )
            messages.reverse()
        else:
            if session is not None and session.status == "active" and session.expires_at <= now:
                session.status = "expired"
                session.ended_at = now
            session = AgentSession(
                widget_id=widget.id,
                chatbot_id=chatbot_id,
                status="active",
                last_activity_at=now,
                expires_at=now + timedelta(minutes=SESSION_IDLE_TIMEOUT_MINUTES),
            )
            db.add(session)
            await db.flush()
            is_new_session = True
            messages = []

    jwt_token = create_widget_token(widget.id, session.id, chatbot.id)
    await db.commit()
    return MountResult(
        chatbot=chatbot,
        widget=widget,
        session=session,
        messages=messages,
        is_new_session=is_new_session,
        is_returning_visitor=is_returning_visitor,
        jwt_token=jwt_token,
    )
