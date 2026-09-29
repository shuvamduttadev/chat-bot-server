import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.services.chatbot_services import get_chatbot_by_id, list_conversations, list_messages
from app.schemas.chatbot_types import ChatbotConversationResponse, ChatbotMessageResponse

router = APIRouter(prefix="/chatbots/{chatbot_id}", tags=["chatbot-conversations"])


def _ensure_chatbot(session: Session, chatbot_id: uuid.UUID, user_id: uuid.UUID):
    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.user_id != user_id:
        raise HTTPException(status_code=404, detail="Chatbot not found.")
    return chatbot


@router.get("/conversations", response_model=List[ChatbotConversationResponse])
def get_conversations(
    chatbot_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    convos = list_conversations(session, chatbot_id=chatbot_id, limit=limit, offset=offset)
    return [ChatbotConversationResponse.model_validate(c, from_attributes=True) for c in convos]


@router.get("/conversations/{conversation_id}/messages", response_model=List[ChatbotMessageResponse])
def get_messages(
    chatbot_id: uuid.UUID,
    conversation_id: uuid.UUID,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    msgs = list_messages(session, conversation_id=conversation_id, limit=limit, offset=offset)
    return [ChatbotMessageResponse.model_validate(m, from_attributes=True) for m in msgs]
