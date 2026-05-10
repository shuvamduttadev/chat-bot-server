# app/api/v1/routes/chatbots.py
import uuid
from typing import List, Annotated

from fastapi import APIRouter, Depends, HTTPException, status, Form
from sqlmodel import Session

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.services.chatbot_services import (
    create_chatbot,
    get_chatbot_by_id,
    list_chatbots,
    update_chatbot,
    archive_chatbot,
)
from app.types.chatbot_types import (
    ChatbotCreateRequest,
    ChatbotResponse,
    ChatbotUpdateRequest,
)

from app.types.api_response_types import ( 
    APIResponse
)

router = APIRouter(prefix="/chatbots", tags=["Chatbots"])


# ----------------------------
# Helper: Ensure chatbot ownership
# ----------------------------
def _get_owned_chatbot(
    session: Session,
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID,
):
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


# ----------------------------
# List Chatbots
# ----------------------------
@router.get("", response_model=APIResponse[List[ChatbotResponse]], response_model_exclude_none=True)
def get_chatbots(
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbots = list_chatbots(session, user_id=user_id)
    return APIResponse(
        success=True,
        message="Chatbots retrieved successfully",
        data=chatbots,
    )


# ----------------------------
# Create Chatbot
# ----------------------------
@router.post(
    "",
    response_model=APIResponse[ChatbotResponse],
    status_code=status.HTTP_201_CREATED,
    response_model_exclude_none=True
)
def create_chatbot_route(
    payload: Annotated[ChatbotCreateRequest, Form()],
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    print("Payload received in create_chatbot_route:", payload)
    print("User ID in create_chatbot_route:", user_id)
    chatbot = create_chatbot(
        session=session,
        user_id=user_id,
        **payload.model_dump(),
    )
    return APIResponse(
        success=True,
        message="Chatbot created successfully",
        data=chatbot,
    )

# ----------------------------
# Get Single Chatbot
# ----------------------------
@router.get("/{chatbot_id}", response_model=APIResponse[ChatbotResponse], response_model_exclude_none=True)
def get_chatbot(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    return APIResponse(
        success=True,
        message="Chatbot retrieved successfully",
        data=_get_owned_chatbot(session, chatbot_id, user_id),
    )

# ----------------------------
# Update Chatbot
# ----------------------------
@router.put("/{chatbot_id}", response_model=APIResponse[ChatbotResponse],status_code=status.HTTP_200_OK, response_model_exclude_none=True)
def update_chatbot_route(
    chatbot_id: uuid.UUID,
    payload: Annotated[ChatbotUpdateRequest, Form()],
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbot = _get_owned_chatbot(session, chatbot_id, user_id)

    updated = update_chatbot(
        session,
        chatbot,
        payload.model_dump(exclude_unset=True),
    )

    return APIResponse(
        success=True,
        message="Chatbot updated successfully",
        data=updated,
    )


# ----------------------------
# Delete (Archive) Chatbot
# ----------------------------
@router.delete("/{chatbot_id}", response_model=APIResponse[ChatbotResponse])
def delete_chatbot(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    chatbot = _get_owned_chatbot(session, chatbot_id, user_id)
    return APIResponse(
        success=True,
        message="Chatbot deleted successfully",
        data=archive_chatbot(session, chatbot),
    )