import json
import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import (
    AWS_SNS_TOPIC_ARN,
    BEDROCK_CHAT_MODEL_ID,
    BEDROCK_REGION,
    WIDGET_TOKEN_EXPIRE_DAYS,
)
from app.db.serialization import column_defaults, column_values
from app.db.session import get_session
from app.models.chatbot_ui_settings import ChatbotUISettings
from app.schemas.api_response_types import APIResponse
from app.schemas.chatbot_types import ChatbotMessageResponse
from app.schemas.widget_types import (
    ConversationListItem,
    ConversationListResponse,
    ConversationStartRequest,
    ConversationStartResponse,
    MessageSendRequest,
    MessageSendResponse,
    WidgetRegisterRequest,
    WidgetRegisterResponse,
)
from app.services.chatbot_services import add_message, get_chatbot_by_id, list_messages
from app.services.widget_chat import reply_events, stream_widget_reply
from app.services.widget_services import (
    create_conversation_for_widget,
    get_conversations_by_widget,
    register_widget,
    verify_widget_token,
)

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
    widget, token, exp, chatbot = register_widget(
        session,
        chatbot_id=payload.chatbot_id,
        ip_address=_get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        cookies=request.cookies,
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

    # 1. Config
    ui = chatbot.ui_settings or ChatbotUISettings()
    ui_values = column_values(ui) if chatbot.ui_settings else column_defaults(ChatbotUISettings)
    # The former Pydantic-backed ORM omitted null UI fields under exclude_none.
    ui_payload = {key: value for key, value in ui_values.items() if value is not None}
    chatbot_dict = column_values(chatbot)
    chatbot_dict.pop("api_key", None)
    chatbot_dict.pop("user_id", None)

    # 2. Conversations
    if not widget:
        raise HTTPException(status_code=403, detail="Invalid or expired widget token.")
    conversations = get_conversations_by_widget(session, widget_id=widget.id)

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
        message="Widget mounted successfully",
        data=WidgetRegisterResponse(
            widget_id=widget.id,
            chatbot_id=widget.chatbot_id,
            widget_token=token,
            expires_at=exp,
            chatbot=chatbot_dict,
            ui=ui_payload,
            conversations=items,
        ),
    )


@router.post(
    "/message/send",
    response_model=APIResponse[MessageSendResponse],
    response_model_exclude_none=True,
)
def send_widget_message(
    payload: MessageSendRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    session: Session = Depends(get_session),
):
    args = _prepare_widget_message(payload, request, session)
    background_tasks.add_task(stream_widget_reply, *args)
    return APIResponse(
        success=True, data=MessageSendResponse(message_id=args[2], status="processing")
    )


def _prepare_widget_message(payload: MessageSendRequest, request: Request, session: Session):
    token = request.cookies.get("widget_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Widget token required."
        )

    widget, token, exp = verify_widget_token(
        session,
        token=token,
        expected_chatbot_id=payload.chatbot_id,
    )

    # if not is_valid or not widget_id:
    #     raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid widget token.")

    if not widget:
        raise HTTPException(status_code=403, detail="Invalid or expired widget token.")

    # validate conversation exists and belongs to widget
    from app.models.chatbot_conversations import ChatbotConversation

    conversation = session.get(ChatbotConversation, payload.conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    if str(conversation.widget_id) != str(widget.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Widget not part of this conversation."
        )

    if getattr(conversation, "status", "active") != "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Conversation is not active."
        )

    chatbot = get_chatbot_by_id(session, payload.chatbot_id)
    if not chatbot or chatbot.deleted_at is not None or chatbot.status != "active":
        raise HTTPException(status_code=404, detail="Active chatbot not found.")
    # Legacy provider settings cannot route requests back to OpenAI. Use the
    # deployment default until that chatbot is explicitly configured for Bedrock.
    use_override = (chatbot.model_provider or "").lower() in {"bedrock", "aws_bedrock", "aws"}
    model_id = (chatbot.model_name if use_override else None) or BEDROCK_CHAT_MODEL_ID
    region = (chatbot.model_region if use_override else None) or BEDROCK_REGION
    if not model_id or not AWS_SNS_TOPIC_ARN:
        raise HTTPException(
            status_code=503, detail="Bedrock chat model and SNS topic must be configured."
        )
    message = add_message(
        session, conversation_id=conversation.id, role="user", content=payload.message
    )
    ids = (conversation.id, payload.chatbot_id, message.id, payload.message, model_id, region)
    # add_message refreshes its record; end that read transaction before waiting
    # for model/network work. Streaming must not hold a SQLite read lock.
    session.commit()
    return ids


@router.post("/message/stream", response_class=StreamingResponse)
def stream_widget_message(
    payload: MessageSendRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    args = _prepare_widget_message(payload, request, session)

    async def events():
        stream = reply_events(*args)
        try:
            async for item in stream:
                data = json.dumps(item, separators=(",", ":"))
                yield f"id: {item['message_id']}:{item['sequence']}\nevent: {item['event']}\ndata: {data}\n\n"
        finally:
            # Cancellation closes the Bedrock stream; do not leave a detached task.
            await stream.aclose()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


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

    widget, token, exp = verify_widget_token(
        session,
        token=token,
        expected_chatbot_id=payload.chatbot_id,
    )

    if not widget:
        raise HTTPException(status_code=403, detail="Invalid or expired widget token.")

    conversation = create_conversation_for_widget(
        session,
        widget_id=widget.id,
        chatbot_id=payload.chatbot_id,
    )

    return APIResponse(
        success=True,
        message="Conversation started successfully",
        data=ConversationStartResponse(
            conversation_id=conversation.id,
        ),
    )


@router.get("/conversations", response_model=APIResponse[ConversationListResponse])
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

    widget, token, exp = verify_widget_token(
        session,
        token=token,
        expected_chatbot_id=chatbot_id,
    )

    # if not is_valid or not widget_id:
    #     raise HTTPException(
    #         status_code=status.HTTP_403_FORBIDDEN,
    #         detail="Invalid widget token.",
    #     )

    if not widget:
        raise HTTPException(status_code=403, detail="Invalid or expired widget token.")
    conversations = get_conversations_by_widget(session, widget_id=widget.id)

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


@router.get("/conversation/messages", response_model=APIResponse[list[ChatbotMessageResponse]])
def get_conversation_messages_route(
    conversation_id: uuid.UUID,
    request: Request,
    session: Session = Depends(get_session),
):
    token = request.cookies.get("widget_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Widget token required.",
        )

    # validate conversation exists
    from app.models.chatbot_conversations import ChatbotConversation

    conversation = session.get(ChatbotConversation, conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    widget, token, exp = verify_widget_token(
        session,
        token=token,
        expected_chatbot_id=conversation.chatbot_id,
    )

    if not widget or not widget.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid widget token.",
        )

    # validate widget is part of conversation
    if str(conversation.widget_id) != str(widget.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Widget not part of this conversation."
        )

    messages = list_messages(session, conversation_id=conversation_id, limit=200, offset=0)

    return APIResponse(
        success=True,
        data=messages,
        # message="Conversation messages retrieved successfully",
    )
