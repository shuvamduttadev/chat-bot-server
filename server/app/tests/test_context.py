from app.services.context import build_llm_messages


def test_build_llm_messages_handles_empty_history():
    messages = build_llm_messages([])
    assert len(messages) == 1
    assert messages[0]["role"] == "system"
