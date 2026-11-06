import uuid
from io import BytesIO

from fastapi.testclient import TestClient

from app.api.v1 import internal_auth
from app.main import app
from app.services import dynamodb as db
from app.services.ingestion import repository
from app.services.ingestion import service as documents
from app.services.llm import chat_service


def test_chat_persists_conversation_and_uses_stored_history(monkeypatch):
    bot_id = uuid.uuid4()
    conversation_id = uuid.uuid4()
    saved = []
    monkeypatch.setattr(internal_auth, "AI_SERVICE_TOKEN", "token")
    monkeypatch.setattr(db, "chatbot", lambda bot: {"status": "active"} if bot == bot_id else None)
    monkeypatch.setattr(db, "conversation", lambda bot, conv: [
        {"role": "user", "content": "Earlier question"},
        {"role": "assistant", "content": "Earlier answer"},
    ])
    monkeypatch.setattr(db, "save_message", lambda *args: saved.append(args))
    monkeypatch.setattr(db, "record_chat", lambda bot: saved.append(("analytics", bot)))
    monkeypatch.setattr(chat_service, "retrieve", lambda *args: ("", []))

    async def answer(**kwargs):
        assert len(kwargs["history"]) == 2
        return "New answer", []

    monkeypatch.setattr(chat_service, "generate_answer", answer)
    with TestClient(app) as client:
        response = client.post("/chat", headers={"Authorization": "Bearer token"}, json={
            "chatbot_id": str(bot_id), "conversation_id": str(conversation_id),
            "message": "New question",
        })
    assert response.status_code == 200
    assert response.json()["conversation_id"] == str(conversation_id)
    assert [(item[2], item[3]) for item in saved[:2]] == [
        ("user", "New question"), ("assistant", "New answer"),
    ]
    assert saved[2] == ("analytics", bot_id)


def test_chunk_lookup_excludes_deleted_documents(monkeypatch):
    bot_id = uuid.uuid4()
    file_id = uuid.uuid4()
    point_id = str(uuid.uuid4())
    monkeypatch.setattr(repository.db, "get", lambda bot, key: (
        {"id": point_id, "file_id": str(file_id)} if key.startswith("CHUNK#") else
        {"id": str(file_id), "status": "deleted", "deleted_at": "today"}
    ))
    assert repository.get_chunks_by_point_ids(bot_id, [point_id]) == []


def test_upload_stores_s3_metadata_and_enqueues_matching_job(monkeypatch):
    bot_id = uuid.uuid4()
    saved = {}
    queued = []
    monkeypatch.setattr(documents, "require_chatbot", lambda bot: {"id": str(bot)})
    monkeypatch.setattr(documents, "upload_fileobj", lambda **kwargs: "s3://document")
    monkeypatch.setattr(documents, "enqueue_job", queued.append)
    monkeypatch.setattr(repository.db, "put", lambda bot, key, item, **kwargs: saved.setdefault(key, item))
    result = documents.upload_document(
        bot_id, fileobj=BytesIO(b"hello"), filename="note.txt", content_type="text/plain"
    )
    assert saved[f"FILE#{result['file_id']}"]["s3_key"] == queued[0]["s3_key"]
    assert saved[f"JOB#{result['job_id']}"]["file_id"] == result["file_id"]
