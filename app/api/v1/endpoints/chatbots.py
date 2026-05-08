import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.services.chatbot_services import (
    archive_chatbot,
    create_chatbot,
    get_chatbot_by_id,
    list_chatbots,
    update_chatbot,
)
from app.types.chatbot_types import ChatbotCreateRequest, ChatbotResponse, ChatbotUpdateRequest

router = APIRouter(prefix="/chatbots", tags=["chatbots"])


def _chatbot_response(chatbot) -> ChatbotResponse:
    return ChatbotResponse.model_validate(chatbot, from_attributes=True)


@router.get("", response_model=List[ChatbotResponse])
def get_chatbots(
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    return [_chatbot_response(c) for c in list_chatbots(session, user_id=user_id)]


@router.post("", response_model=ChatbotResponse, status_code=status.HTTP_201_CREATED)
def create_chatbot_route(
    payload: ChatbotCreateRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbot = create_chatbot(
        session,
        user_id=user_id,
        name=payload.name,
        slug=payload.slug,
        welcome_message=payload.welcome_message,
        tooltip_text=payload.tooltip_text,
        input_placeholder=payload.input_placeholder,
        model_name=payload.model_name,
        model_provider=payload.model_provider,
        temperature=payload.temperature,
        top_p=payload.top_p,
        max_tokens=payload.max_tokens,
    )
    return _chatbot_response(chatbot)


@router.get("/{chatbot_id}", response_model=ChatbotResponse)
def get_chatbot(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.user_id != user_id:
        raise HTTPException(status_code=404, detail="Chatbot not found.")
    return _chatbot_response(chatbot)


@router.patch("/{chatbot_id}", response_model=ChatbotResponse)
def update_chatbot_route(
    chatbot_id: uuid.UUID,
    payload: ChatbotUpdateRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.user_id != user_id:
        raise HTTPException(status_code=404, detail="Chatbot not found.")
    updated = update_chatbot(session, chatbot, payload.model_dump(exclude_unset=True))
    return _chatbot_response(updated)


@router.delete("/{chatbot_id}", response_model=ChatbotResponse)
def delete_chatbot(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.user_id != user_id:
        raise HTTPException(status_code=404, detail="Chatbot not found.")
    archived = archive_chatbot(session, chatbot)
    return _chatbot_response(archived)
