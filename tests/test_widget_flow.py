import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import get_session
from app.main import app
from app.models.chatbot_messages import ChatbotMessage
from app.services.auth_services import create_user
from app.services.chatbot_services import create_chatbot


@pytest.fixture
def widget_client(session, monkeypatch):
    user = create_user(session, "widget@example.com", "securePassword123")
    bot = create_chatbot(session, user_id=user.id, name="Widget bot")
    app.dependency_overrides[get_session] = lambda: session

    async def reply(*args):
        pass

    monkeypatch.setattr("app.api.v1.endpoints.widget.stream_widget_reply", reply)
    with TestClient(app, base_url="https://testserver") as client:
        yield client, bot
    app.dependency_overrides.clear()


def test_mount_conversation_message_roundtrip(widget_client, session):
    client, bot = widget_client
    mounted = client.post("/v1/chatbot/widgets/mount", json={"chatbot_id": str(bot.id)})
    assert mounted.status_code == 200, mounted.text
    data = mounted.json()["data"]
    assert data["ui"]["chat_window_height"] == 720
    assert "brand_logo" not in data["ui"]
    assert "api_key" not in data["chatbot"]
    assert "user_id" not in data["chatbot"]
    started = client.post(
        "/v1/chatbot/widgets/conversation/start", json={"chatbot_id": str(bot.id)}
    )
    assert started.status_code == 200, started.text
    conversation_id = started.json()["data"]["conversation_id"]
    sent = client.post(
        "/v1/chatbot/widgets/message/send",
        json={
            "chatbot_id": str(bot.id),
            "conversation_id": conversation_id,
            "message": "Hello",
        },
    )
    assert sent.status_code == 200, sent.text
    messages = client.get(
        "/v1/chatbot/widgets/conversation/messages", params={"conversation_id": conversation_id}
    )
    assert messages.status_code == 200, messages.text
    assert messages.json()["data"][0]["content"] == "Hello"
    assert session.scalar(select(ChatbotMessage)).content == "Hello"


@pytest.mark.parametrize(
    "path,payload",
    [
        ("/conversation/start", {}),
        ("/message/send", {"conversation_id": str(uuid.uuid4()), "message": "Hello"}),
    ],
)
def test_invalid_widget_token_is_rejected(widget_client, path, payload):
    client, bot = widget_client
    client.cookies.set("widget_token", "invalid")
    response = client.post(
        "/v1/chatbot/widgets" + path, json={"chatbot_id": str(bot.id), **payload}
    )
    assert response.status_code == 403


def test_pusher_endpoint_is_retired(widget_client):
    client, _ = widget_client
    assert client.post("/v1/pusher/auth").status_code == 404


def test_sse_stream_requires_owning_widget(widget_client, monkeypatch):
    client, bot = widget_client
    client.post("/v1/chatbot/widgets/mount", json={"chatbot_id": str(bot.id)})
    started = client.post(
        "/v1/chatbot/widgets/conversation/start", json={"chatbot_id": str(bot.id)}
    )
    conversation_id = started.json()["data"]["conversation_id"]

    async def events(*args):
        yield {
            "event": "message.chunk",
            "sequence": 0,
            "message_id": str(args[2]),
            "data": {"chunk": "Hello"},
        }
        yield {
            "event": "message.completed",
            "sequence": 1,
            "message_id": str(args[2]),
            "data": {"is_final": True},
        }

    monkeypatch.setattr("app.api.v1.endpoints.widget.reply_events", events)
    payload = {"chatbot_id": str(bot.id), "conversation_id": conversation_id, "message": "Hi"}
    response = client.post("/v1/chatbot/widgets/message/stream", json=payload)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: message.chunk" in response.text
    assert "event: message.completed" in response.text
    client.cookies.clear()
    assert client.post("/v1/chatbot/widgets/message/stream", json=payload).status_code == 401
    client.post("/v1/chatbot/widgets/mount", json={"chatbot_id": str(bot.id)})
    assert client.post("/v1/chatbot/widgets/message/stream", json=payload).status_code == 403
