import asyncio
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlmodel import Session

from app.db.session import engine, get_session
from app.services.chatbot_services import get_chatbot_by_id, add_message, list_messages
from app.services.widget_services import (
    register_widget,
    verify_widget_token,
    create_conversation_for_widget,
    get_conversations_by_widget,
)
from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.core.config import FRONTEND_URL, WIDGET_TOKEN_EXPIRE_DAYS
from app.types.api_response_types import APIResponse
from app.types.widget_types import (
    ChatbotConfigFeatures,
    ChatbotConfigWidget,
    ChatbotConfigColors,
    ChatbotDetailsResponse,
    WidgetRegisterRequest,
    WidgetRegisterResponse,
    WidgetVerifyResponse,
    ConversationStartRequest,
    ConversationStartResponse,
    ConversationListResponse,
    ConversationListItem,
    MessageSendRequest,
    MessageSendResponse,
)
from app.core.config import OPENAI_MODEL
from app.services.pusher_services import pusher_trigger
from app.services.streaming import stream_chat
from app.services.context import build_llm_messages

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
    "/mount",
    response_model=APIResponse[WidgetRegisterResponse],
    response_model_exclude_none=True,
)
def register_widget_route(
    payload: WidgetRegisterRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
):
    widget, token, exp = register_widget(
        session,
        chatbot_id=payload.chatbot_id,
        ip_address=_get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        cookies=request.cookies
    )

    response.set_cookie(
        key="widget_token",
        value=token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=WIDGET_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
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


# @router.get(
#     "/{chatbot_id}/verify",
#     response_model=APIResponse[WidgetVerifyResponse],
#     response_model_exclude_none=True,
# )
# def verify_widget_route(
#     chatbot_id: uuid.UUID,
#     request: Request,
#     session: Session = Depends(get_session),
# ):
#     token = request.cookies.get("widget_token")
#     if not token:
#         return APIResponse(
#             success=True,
#             data=WidgetVerifyResponse(widget_id=None, is_valid=False),
#         )

#     widget_id, is_valid = verify_widget_token(
#         session,
#         token=token,
#         expected_chatbot_id=chatbot_id,
#     )

#     return APIResponse(
#         success=True,
#         data=WidgetVerifyResponse(widget_id=widget_id, is_valid=is_valid),
#     )


@router.post(
    "/conversation/start",
    response_model=APIResponse[ConversationStartResponse],
    response_model_exclude_none=True,
)
def start_conversation_route(
    payload: ConversationStartRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    token = request.cookies.get("widget_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Widget token required.",
        )

    widget_id, is_valid = verify_widget_token(
        session,
        token=token,
        expected_chatbot_id=payload.chatbot_id,
    )

    if not is_valid or not widget_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid widget token.",
        )

    conversation = create_conversation_for_widget(
        session,
        widget_id=widget_id,
        chatbot_id=payload.chatbot_id,
    )

    return APIResponse(
        success=True,
        message="Conversation started successfully",
        data=ConversationStartResponse(
            conversation_id=conversation.id,
        ),
    )


@router.get(
    "/conversations",
    response_model=APIResponse[ConversationListResponse],
    response_model_exclude_none=False,
)
def list_conversations_route(
    chatbot_id: uuid.UUID,
    request: Request,
    session: Session = Depends(get_session),
):
    token = request.cookies.get("widget_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Widget token required.",
        )

    widget_id, is_valid = verify_widget_token(
        session,
        token=token,
        expected_chatbot_id=chatbot_id,
    )

    if not is_valid or not widget_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid widget token.",
        )

    conversations = get_conversations_by_widget(session, widget_id=widget_id)
    
    items = [
        ConversationListItem(
            id=conv.id,
            chatbot_id=conv.chatbot_id,
            title=conv.title,
            status=conv.status,
            started_at=int(conv.started_at.timestamp()),
            last_message_at=int(conv.last_message_at.timestamp()) if conv.last_message_at else None,
            ended_at=int(conv.ended_at.timestamp()) if conv.ended_at else None,
        )
        for conv in conversations
    ]

    return APIResponse(
        success=True,
        data=ConversationListResponse(conversations=items),
    )


@router.post(
    "/message/send",
    response_model=APIResponse[MessageSendResponse],
    response_model_exclude_none=True,
)
async def send_widget_message(
    payload: MessageSendRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    token = request.cookies.get("widget_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Widget token required.")

    widget_id, is_valid = verify_widget_token(
        session,
        token=token,
        expected_chatbot_id=payload.chatbot_id,
    )

    if not is_valid or not widget_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid widget token.")

    # validate conversation exists and belongs to widget
    from app.schemas.chatbot_conversations import ChatbotConversation
    conversation = session.get(ChatbotConversation, payload.conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    if str(conversation.widget_id) != str(widget_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Widget not part of this conversation.")

    if getattr(conversation, "status", "active") != "active":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Conversation is not active.")

    # insert user message
    message = add_message(session, conversation_id=conversation.id, role="user", content=payload.message)

    # mark conversation as incomplete and update last_message_at
    from datetime import datetime, timezone
    conversation.last_message_at = datetime.now(timezone.utc)
    conversation.is_complete = False
    session.add(conversation)
    session.commit()

    # background LLM streaming task
    async def _stream_and_publish_for_widget(conversation_id: uuid.UUID, chatbot_id: uuid.UUID, message_id: uuid.UUID):
        from sqlmodel import Session as SQLSession

        channel_name = f"private-session-{conversation_id}"
        assistant_chunks: list[str] = []

        with SQLSession(engine) as bg_sess:
            messages = list_messages(bg_sess, conversation_id=conversation_id, limit=500, offset=0)
            turns = [{"role": m.role, "content": m.content or ""} for m in messages]
            llm_messages = build_llm_messages(turns)

        pusher_trigger(
            channel=channel_name,
            event="status",
            data={"type": "status", "message": "connected", "chatbot_id": str(chatbot_id), "conversation_id": str(conversation_id)},
        )

        try:
            async for delta in stream_chat(llm_messages, payload.model if (getattr(payload, 'model', None)) else OPENAI_MODEL):
                assistant_chunks.append(delta)
                pusher_trigger(
                    channel=channel_name,
                    event="message.chunk",
                    data={"message_id": str(message_id), "chunk": delta, "is_final": False},
                )

        except Exception as exc:
            pusher_trigger(channel=channel_name, event="message.chunk", data={"message_id": str(message_id), "chunk": "", "is_final": True})
        else:
            assistant_text = "".join(assistant_chunks).strip()
            if assistant_text:
                with SQLSession(engine) as bg_sess:
                    add_message(bg_sess, conversation_id=conversation_id, role="assistant", content=assistant_text)
                    # mark conversation complete and update last_message_at
                    conv = bg_sess.get(ChatbotConversation, conversation_id)
                    if conv:
                        from datetime import datetime, timezone
                        conv.last_message_at = datetime.now(timezone.utc)
                        conv.is_complete = True
                        bg_sess.add(conv)
                        bg_sess.commit()

            pusher_trigger(channel=channel_name, event="message.chunk", data={"message_id": str(message_id), "chunk": "", "is_final": True})

    asyncio.create_task(_stream_and_publish_for_widget(conversation.id, payload.chatbot_id, message.id))

    return APIResponse(success=True, data=MessageSendResponse(message_id=message.id, status="processing"))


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
