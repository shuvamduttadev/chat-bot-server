# app/api/v1/routes/chatbot_ui.py

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status, Form
from sqlmodel import Session

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session

from app.schemas.chatbot import Chatbot
from app.types.chatbot_ui_types import (
    ChatbotUIResponse,
    ChatbotUIUpdateRequest,
)

from app.types.api_response_types import APIResponse

from app.services.chatbot_services import get_chatbot_by_id
from app.services.chatbot_ui_services import (
    get_or_create_ui_settings,
    update_ui_settings,
)

router = APIRouter(prefix="/chatbot/appearance", tags=["Chatbot Appearance"])


# ============================================================
# Ownership Helper
# ============================================================

def _get_owned_chatbot(
    session: Session,
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Chatbot:
    chatbot = get_chatbot_by_id(session, chatbot_id)

    if (
        not chatbot
        or chatbot.deleted_at is not None
        or chatbot.user_id != user_id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chatbot not found.",
        )

    return chatbot


# ============================================================
# Get Appearance Settings
# ============================================================

@router.get(
    "/{chatbot_id}",
    response_model=APIResponse[ChatbotUIResponse],
    # response_model_exclude_none=True
)
def get_chatbot_ui(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbot = _get_owned_chatbot(session, chatbot_id, user_id)

    settings = get_or_create_ui_settings(session, chatbot.id)

    return APIResponse(
        success=True,
        message="Chatbot appearance retrieved successfully",
        data=settings,
    )


# ============================================================
# Update Appearance Settings
# ============================================================
@router.put(
    "/{chatbot_id}",
    response_model=APIResponse[ChatbotUIResponse],
)
def update_chatbot_ui(
    chatbot_id: uuid.UUID,
    payload: Annotated[ChatbotUIUpdateRequest, Form()],
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbot = _get_owned_chatbot(session, chatbot_id, user_id)

    updated = update_ui_settings(
        session=session,
        chatbot=chatbot,
        payload=payload,
    )

    return APIResponse(
        success=True,
        message="Chatbot appearance updated successfully",
        data=updated,
    )