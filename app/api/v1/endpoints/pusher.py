from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlmodel import Session

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.schemas.chatbot_conversations import ChatbotConversation
from app.services.chatbot_services import get_chatbot_by_id
from app.services.pusher_services import pusher_authenticate

router = APIRouter(prefix="/pusher", tags=["pusher"])

_CHANNEL_RE = re.compile(r"^private-chatbot-([0-9a-f]{32})-([0-9a-f]{32})$")


@router.post("/auth")
def pusher_auth(
    socket_id: str = Form(...),
    channel_name: str = Form(...),
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    match = _CHANNEL_RE.match(channel_name or "")
    if not match:
        raise HTTPException(status_code=400, detail="Invalid channel name.")

    chatbot_id = uuid.UUID(hex=match.group(1))
    conversation_id = uuid.UUID(hex=match.group(2))

    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.user_id != user_id:
        raise HTTPException(status_code=403, detail="Not allowed.")

    conversation = session.get(ChatbotConversation, conversation_id)
    if not conversation or conversation.chatbot_id != chatbot_id:
        raise HTTPException(status_code=403, detail="Not allowed.")

    return pusher_authenticate(channel_name=channel_name, socket_id=socket_id)
