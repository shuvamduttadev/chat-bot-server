import uuid

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import COOKIE_SECURE, WIDGET_TOKEN_TTL_DAYS
from app.core.constants import WIDGET_COOKIE_PREFIX
from app.db.session import get_db
from app.schemas.mount import (
    ChatbotPublic,
    MessagePublic,
    MountRequest,
    MountResponse,
    SessionPublic,
    WidgetPublic,
)
from app.services.mount_service import mount_widget


router = APIRouter(tags=["widget"])


@router.post("/{chatbot_id}", response_model=MountResponse)
async def mount(
    chatbot_id: uuid.UUID,
    http_request: Request,
    body: MountRequest | None = None,
    user_agent: str | None = Header(default=None, alias="User-Agent"),
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    cookie_name = f"{WIDGET_COOKIE_PREFIX}{chatbot_id}"
    result = await mount_widget(
        db=db,
        chatbot_id=chatbot_id,
        parent_origin=body.parent_origin if body else None,
        user_agent=user_agent,
        token=http_request.cookies.get(cookie_name),
    )

    response_model = MountResponse(
        chatbot=ChatbotPublic(
            id=result.chatbot.id,
            agent_name=result.chatbot.agent_name,
            agent_avatar=result.chatbot.agent_avatar,
            welcome_message=result.chatbot.welcome_message,
            instructions=result.chatbot.instructions,
        ),
        widget=WidgetPublic(id=result.widget.id),
        session=SessionPublic(
            id=result.session.id,
            is_new=result.is_new_session,
            expires_at=result.session.expires_at,
        ),
        is_returning_visitor=result.is_returning_visitor,
        messages=[
            MessagePublic(
                id=message.id,
                role=message.role,
                content=message.content,
                sources=message.sources,
                created_at=message.created_at,
            )
            for message in result.messages
        ],
    )

    response = JSONResponse(content=response_model.model_dump(mode="json"))
    response.set_cookie(
        key=cookie_name,
        value=result.jwt_token,
        max_age=WIDGET_TOKEN_TTL_DAYS * 86400,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="none",
        path="/",
    )
    set_cookie = response.headers.get("set-cookie")
    if set_cookie and "Partitioned" not in set_cookie:
        response.headers["set-cookie"] = f"{set_cookie}; Partitioned"
    return response
