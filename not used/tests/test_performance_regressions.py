from datetime import datetime, timedelta
from io import BytesIO

import pytest
from fastapi import HTTPException, UploadFile
from sqlalchemy import event

from app.api.v1.endpoints.chatbot_file import _hash_and_size
from app.models.chatbot_messages import ChatbotMessage
from app.services.auth_services import create_user
from app.services.chatbot_services import create_chatbot, list_messages
from app.services.widget_services import (
    create_conversation_for_widget,
    register_widget,
    verify_widget_token,
)


def test_recent_context_uses_latest_messages_and_token_verification_does_not_commit(session):
    user = create_user(session, "context@example.com", "securePassword123")
    bot = create_chatbot(session, user_id=user.id, name="History")
    widget, token, _, _ = register_widget(
        session, chatbot_id=bot.id, ip_address=None, user_agent=None, cookies={}
    )
    conversation = create_conversation_for_widget(session, widget_id=widget.id, chatbot_id=bot.id)
    for i in range(10):
        session.add(
            ChatbotMessage(
                conversation_id=conversation.id,
                role="user",
                content=str(i),
                created_at=datetime(2026, 1, 1) + timedelta(seconds=i),
            )
        )
    session.commit()
    messages = list_messages(session, conversation_id=conversation.id, limit=3, newest=True)
    assert [m.content for m in messages] == ["7", "8", "9"]
    commits = []
    event.listen(session, "after_commit", lambda _: commits.append(True))
    assert verify_widget_token(session, token=token, expected_chatbot_id=bot.id)[0] == widget
    assert not commits


def test_upload_limit_and_rewind(monkeypatch):
    monkeypatch.setattr("app.api.v1.endpoints.chatbot_file.MAX_FILE_MB", 1)
    upload = UploadFile(file=BytesIO(b"hello"), filename="sample.txt")
    _, size = _hash_and_size(upload)
    assert size == 5
    assert upload.file.tell() == 0
    with pytest.raises(HTTPException) as exc:
        _hash_and_size(UploadFile(file=BytesIO(b"x" * (1024 * 1024 + 1))))
    assert exc.value.status_code == 413
