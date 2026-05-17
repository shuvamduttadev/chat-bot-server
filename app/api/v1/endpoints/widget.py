import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session

from app.db.session import get_session
from app.services.widget_services import register_widget
from app.services.chatbot_services import get_chatbot_by_id
from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.core.config import FRONTEND_URL
from app.types.widget_types import ChatbotDetailsResponse, ChatbotConfigColors, ChatbotConfigWidget, ChatbotConfigFeatures
from fastapi import HTTPException, status
from app.types.api_response_types import APIResponse
from app.types.widget_types import WidgetRegisterRequest, WidgetRegisterResponse

router = APIRouter(prefix="/chatbot/widgets", tags=["Widget"])


def _get_client_ip(request: Request) -> Optional[str]:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        # X-Forwarded-For can be a comma-separated chain; client is first.
        return forwarded_for.split(",")[0].strip() or None
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip() or None
    if request.client:
        return request.client.host
    return None


@router.post(
    "/register",
    response_model=APIResponse[WidgetRegisterResponse],
    response_model_exclude_none=True,
)
def register_widget_route(
    payload: WidgetRegisterRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    widget, token, exp = register_widget(
        session,
        chatbot_id=payload.chatbot_id,
        ip_address=_get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )

    return APIResponse(
        success=True,
        message="Widget registered successfully",
        data=WidgetRegisterResponse(
            widget_id=widget.id,
            chatbot_id=widget.chatbot_id,
            widget_token=token,
            expires_at=exp,
        ),
    )



@router.get("/{chatbot_id}/config", response_model=APIResponse[ChatbotDetailsResponse])
def get_chatbot_config(
    chatbot_id: uuid.UUID,
    session: Session = Depends(get_session),
):
    chatbot = get_chatbot_by_id(session, chatbot_id)
    if not chatbot or getattr(chatbot, "deleted_at", None) is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chatbot not found")

    ui = chatbot.ui_settings or ChatbotUISettings()

    colors = ChatbotConfigColors(
        primary=ui.primary_color,
        primaryDark=ui.primary_dark_color,
        accent=ui.accent_color,
        surface=ui.surface_color,
        surfaceAlt=ui.surface_alt_color,
        border=ui.border_color,
        text=ui.text_color,
        muted=ui.muted_text_color,
    )

    # widget sizing
    width = ui.chat_width
    height = ui.chat_height
    expanded_width = max(width + 160, width)
    expanded_height = max(height + 100, height)

    widget_cfg = ChatbotConfigWidget(
        position="bottom-right",
        width=width,
        height=height,
        expandedWidth=expanded_width,
        expandedHeight=expanded_height,
        autoOpen=(ui.auto_open_mode != "disabled"),
        autoOpenDelayMs=ui.auto_open_delay_seconds * 1000,
    )

    chat_menu_options: list[str] = []
    if ui.allow_chat_conversation_clear:
        chat_menu_options.append("clear")
    if ui.allow_chat_conversation_delete:
        chat_menu_options.append("delete")
    if ui.allow_chat_conversation_share:
        chat_menu_options.append("share")

    features = ChatbotConfigFeatures(
        showExpandButton=ui.show_window_expand_collapse,
        showChatMenuButton=ui.show_chat_menu,
        chatMenuOptions=chat_menu_options,
        showCopyButton=ui.show_copy_button,
        showFeedbackButtons=ui.show_feedback_button,
        showAttachmentButton=ui.allow_file_upload,
        showMicButton=ui.allow_voice_to_text,
    )

    endpoint = FRONTEND_URL

    data = ChatbotDetailsResponse(
        appId=chatbot.api_key,
        endpoint=endpoint,
        title=chatbot.name,
        subtitle=None,
        logo=ui.brand_logo_url,
        greeting=ui.brand_welcome_message,
        colors=colors,
        widget=widget_cfg,
        features=features,
    )

    return APIResponse(success=True, data=data)
