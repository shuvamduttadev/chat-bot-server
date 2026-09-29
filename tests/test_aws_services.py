import asyncio
import json
from io import BytesIO
from types import SimpleNamespace

import pytest

from app.core import bedrock_client
from app.services import s3_service, sns_service, streaming, widget_chat


def test_bedrock_model_uses_langchain_configuration(monkeypatch):
    settings = []
    monkeypatch.setattr(
        bedrock_client, "ChatBedrockConverse", lambda **kw: settings.append(kw) or object()
    )
    bedrock_client.get_chat_model.cache_clear()
    try:
        first = bedrock_client.get_chat_model("amazon.nova-lite-v1:0", "us-east-1")
        assert first is bedrock_client.get_chat_model("amazon.nova-lite-v1:0", "us-east-1")
        assert settings[0]["model"] == "amazon.nova-lite-v1:0"
        assert settings[0]["region_name"] == "us-east-1"
        assert "api_key" not in settings[0]
    finally:
        bedrock_client.get_chat_model.cache_clear()


def test_bedrock_stream_yields_only_text_and_closes(monkeypatch):
    closed = []

    class Chat:
        async def astream(self, messages):
            assert messages[0]["role"] == "system"
            try:
                yield SimpleNamespace(content="Hello")
                yield SimpleNamespace(
                    content=[
                        {"type": "text", "text": " world"},
                        {"type": "reasoning", "text": "private"},
                    ]
                )
                yield SimpleNamespace(content=[])
            finally:
                closed.append(True)

    monkeypatch.setattr(streaming, "get_chat_model", lambda *args: Chat())

    async def consume():
        return [
            chunk async for chunk in streaming.stream_chat([{"role": "system", "content": "Help"}])
        ]

    assert asyncio.run(consume()) == ["Hello", " world"]
    assert closed == [True]


@pytest.mark.parametrize("fifo", [False, True])
def test_sns_envelope_attributes_and_fifo_ids(monkeypatch, fifo):
    calls = []
    monkeypatch.setattr(
        sns_service,
        "AWS_SNS_TOPIC_ARN",
        "arn:aws:sns:us-east-1:123456789012:chat" + (".fifo" if fifo else ""),
    )
    monkeypatch.setattr(
        sns_service,
        "get_sns_client",
        lambda: SimpleNamespace(publish=lambda **kw: calls.append(kw) or {"MessageId": "sns-id"}),
    )
    assert (
        sns_service.publish_chat_event(
            chatbot_id="bot",
            conversation_id="conversation",
            message_id="message",
            event="message.chunk",
            sequence=2,
            data={"chunk": "Hello"},
        )
        == "sns-id"
    )
    body = json.loads(calls[0]["Message"])
    assert body["sequence"] == 2
    assert body["conversation_id"] == "conversation"
    assert calls[0]["MessageAttributes"]["event"]["StringValue"] == "message.chunk"
    if fifo:
        assert calls[0]["MessageGroupId"] == "conversation"
        assert calls[0]["MessageDeduplicationId"] == body["event_id"]
    else:
        assert "MessageGroupId" not in calls[0]


def test_s3_private_encrypted_upload_download_and_signing(monkeypatch, tmp_path):
    uploads, downloads, links = [], [], []
    client = SimpleNamespace(
        upload_fileobj=lambda **kw: uploads.append(kw),
        download_file=lambda **kw: downloads.append(kw),
        generate_presigned_url=lambda *args, **kw: links.append((args, kw)) or "signed-url",
    )
    monkeypatch.setattr(s3_service, "get_s3_client", lambda: client)
    monkeypatch.setattr(s3_service, "AWS_S3_BUCKET", "private-documents")
    monkeypatch.setattr(s3_service, "AWS_S3_BUCKET_REGION", "us-east-1")
    monkeypatch.setattr(s3_service, "AWS_S3_KMS_KEY_ID", "")
    s3_service.upload_fileobj(
        fileobj=BytesIO(b"text"), key="bot/file.txt", content_type="text/plain"
    )
    assert uploads[0]["Bucket"] == "private-documents"
    assert uploads[0]["ExtraArgs"]["ServerSideEncryption"] == "AES256"
    assert "ACL" not in uploads[0]["ExtraArgs"]
    monkeypatch.setattr(s3_service, "AWS_S3_KMS_KEY_ID", "kms-key")
    s3_service.upload_fileobj(
        fileobj=BytesIO(b"text"), key="bot/other.txt", content_type="text/plain"
    )
    assert uploads[1]["ExtraArgs"]["SSEKMSKeyId"] == "kms-key"
    s3_service.download_to_path(key="bot/file.txt", path=tmp_path / "source.txt")
    assert downloads[0]["Key"] == "bot/file.txt"
    assert s3_service.create_download_url(key="bot/file.txt") == "signed-url"
    assert links[0][1]["ExpiresIn"] == 300


def test_sns_failure_does_not_discard_successful_reply(monkeypatch):
    saved = []
    monkeypatch.setattr(widget_chat, "_load_context", lambda *args: [])
    monkeypatch.setattr(
        widget_chat, "_save_reply", lambda *args: saved.append(args) or "assistant-id"
    )

    def unavailable(**kw):
        raise RuntimeError("SNS unavailable")

    monkeypatch.setattr(widget_chat, "publish_chat_event", unavailable)

    async def stream(*args):
        yield "A reply"

    monkeypatch.setattr(widget_chat, "stream_chat", stream)

    async def consume():
        return [
            event
            async for event in widget_chat.reply_events("conversation", "bot", "message", "Hi")
        ]

    events = asyncio.run(consume())
    assert saved == [("conversation", "A reply")]
    assert events[-1]["data"]["status"] == "completed"
