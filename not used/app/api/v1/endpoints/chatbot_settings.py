import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.services.chatbot_services import (
    get_chatbot_by_id,
    get_or_create_analytics_settings,
    get_or_create_behavior_settings,
    get_or_create_limits,
    get_or_create_ui_settings,
    get_or_create_window_settings,
    update_settings,
)
from app.schemas.chatbot_types import (
    ChatbotAnalyticsSettingsUpdate,
    ChatbotBehaviorSettingsUpdate,
    ChatbotLimitsUpdate,
    ChatbotUISettingsUpdate,
    ChatbotWindowSettingsUpdate,
)

router = APIRouter(prefix="/chatbots/{chatbot_id}", tags=["chatbot-settings"])


def _ensure_chatbot(session: Session, chatbot_id: uuid.UUID, user_id: uuid.UUID):
    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.user_id != user_id:
        raise HTTPException(status_code=404, detail="Chatbot not found.")
    return chatbot


@router.get("/ui-settings")
def get_ui_settings(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    return get_or_create_ui_settings(session, chatbot_id).model_dump()


@router.put("/ui-settings")
def update_ui_settings(
    chatbot_id: uuid.UUID,
    payload: ChatbotUISettingsUpdate,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    settings_obj = get_or_create_ui_settings(session, chatbot_id)
    updated = update_settings(session, settings_obj, payload.model_dump(exclude_unset=True))
    return updated.model_dump()


@router.get("/behavior-settings")
def get_behavior_settings(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    return get_or_create_behavior_settings(session, chatbot_id).model_dump()


@router.put("/behavior-settings")
def update_behavior_settings(
    chatbot_id: uuid.UUID,
    payload: ChatbotBehaviorSettingsUpdate,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    settings_obj = get_or_create_behavior_settings(session, chatbot_id)
    updated = update_settings(session, settings_obj, payload.model_dump(exclude_unset=True))
    return updated.model_dump()


@router.get("/window-settings")
def get_window_settings(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    return get_or_create_window_settings(session, chatbot_id).model_dump()


@router.put("/window-settings")
def update_window_settings(
    chatbot_id: uuid.UUID,
    payload: ChatbotWindowSettingsUpdate,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    settings_obj = get_or_create_window_settings(session, chatbot_id)
    updated = update_settings(session, settings_obj, payload.model_dump(exclude_unset=True))
    return updated.model_dump()


@router.get("/limits")
def get_limits(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    return get_or_create_limits(session, chatbot_id).model_dump()


@router.put("/limits")
def update_limits(
    chatbot_id: uuid.UUID,
    payload: ChatbotLimitsUpdate,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    settings_obj = get_or_create_limits(session, chatbot_id)
    updated = update_settings(session, settings_obj, payload.model_dump(exclude_unset=True))
    return updated.model_dump()


@router.get("/analytics-settings")
def get_analytics_settings(
    chatbot_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    return get_or_create_analytics_settings(session, chatbot_id).model_dump()


@router.put("/analytics-settings")
def update_analytics_settings(
    chatbot_id: uuid.UUID,
    payload: ChatbotAnalyticsSettingsUpdate,
    user_id: uuid.UUID = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    _ensure_chatbot(session, chatbot_id, user_id)
    settings_obj = get_or_create_analytics_settings(session, chatbot_id)
    updated = update_settings(session, settings_obj, payload.model_dump(exclude_unset=True))
    return updated.model_dump()
