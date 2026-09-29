import re
import uuid

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models.chatbot_conversations import ChatbotConversation
from app.services.pusher_services import pusher_authenticate
from app.services.widget_services import verify_widget_token

router = APIRouter(prefix="/pusher", tags=["pusher"])

_CHANNEL_RE = re.compile(
    r"^private-session-([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$"
)


class PusherAuthPayload(BaseModel):
    socket_id: str
    channel_name: str


@router.post("/auth")
def pusher_auth(
    socket_id: str = Form(...),
    channel_name: str = Form(...),
    request: Request = None,
    session: Session = Depends(get_session),
):
    match = _CHANNEL_RE.match(channel_name or "")
    if not match:
        raise HTTPException(status_code=400, detail="Invalid channel name format.")

    session_id = uuid.UUID(match.group(1))
    # print(request.cookies)
    # widget_token = request.cookies.get("widget_token")
    # if not widget_token:
    #     raise HTTPException(status_code=401, detail="Missing widget_token in cookies.")

    conversation = session.get(ChatbotConversation, session_id)
    if not conversation:
        raise HTTPException(status_code=403, detail="Session not found.")

    chatbot_id = conversation.chatbot_id

    token = request.cookies.get("widget_token") if request else None
    if not token:
        raise HTTPException(status_code=401, detail="Widget token required.")
    widget, _, _ = verify_widget_token(session, token=token, expected_chatbot_id=chatbot_id)
    if not widget or widget.id != conversation.widget_id:
        raise HTTPException(status_code=403, detail="Widget not part of this conversation.")

    # widget_id, is_valid = verify_widget_token(
    #     session=session,
    #     token=widget_token,
    #     expected_chatbot_id=chatbot_id,
    # )

    # if not is_valid:
    #     raise HTTPException(status_code=403, detail="Invalid or expired widget token.")

    return pusher_authenticate(
        channel_name=channel_name,
        socket_id=socket_id,
    )
