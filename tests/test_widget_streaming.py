import asyncio
import uuid

import pytest

from app.services import widget_chat


@pytest.mark.parametrize("fail", [False, True])
def test_stream_completion_and_persistence(monkeypatch, fail):
    events, saved = [], []
    monkeypatch.setattr(widget_chat, "_load_context", lambda *args: [])
    monkeypatch.setattr(widget_chat, "_save_reply", lambda *args: saved.append(args))
    monkeypatch.setattr(widget_chat, "publish_chat_event", lambda **kw: events.append(kw))

    async def stream(*args):
        if fail:
            raise RuntimeError("upstream unavailable")
        yield "Hello "
        yield "world"

    monkeypatch.setattr(widget_chat, "stream_chat", stream)
    conversation, chatbot, message = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    asyncio.run(widget_chat.stream_widget_reply(conversation, chatbot, message, "Hi"))
    assert events[-1]["event"] == "message.completed"
    assert events[-1]["data"]["status"] == ("failed" if fail else "completed")
    assert events[-1]["data"]["is_final"] is True
    assert [item["sequence"] for item in events] == list(range(len(events)))
    assert saved == ([] if fail else [(conversation, "Hello world")])
