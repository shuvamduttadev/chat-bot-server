import asyncio
import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.api.v1 import internal_auth
from app.db.session import get_session
from app.main import app
from app.models.chatbot import Chatbot
from app.schemas.ai_chat import Source
from app.services.ingestion import service as knowledge_api
from app.services.llm import agent, chat_service
from app.services.llm.tools import calculate
from app.services.retrieval import retriever as knowledge
from app.services.vectordb import vector_store
from app.services.vectordb.vector_store import SearchResult


def test_chat_requires_service_token_and_scopes_chatbot(monkeypatch):
    chatbot_id = uuid.uuid4()
    monkeypatch.setattr(internal_auth, "AI_SERVICE_TOKEN", "test-service-token")
    app.dependency_overrides[get_session] = lambda: SimpleNamespace(
        get=lambda model, key: (
            SimpleNamespace(
                id=key, deleted_at=None, status="active", model_name=None, model_region=None
            )
            if model is Chatbot and key == chatbot_id
            else None
        )
    )
    monkeypatch.setattr(
        chat_service,
        "retrieve",
        lambda bot_id, query: (
            "[1] The answer is 42",
            [Source(file_id=uuid.uuid4(), chunk_id=uuid.uuid4(), score=0.9)],
        ),
    )

    async def fake_answer(**kwargs):
        assert kwargs["context"] == "[1] The answer is 42"
        return "The answer is 42", ["current_utc_time"]

    monkeypatch.setattr(chat_service, "generate_answer", fake_answer)
    try:
        with TestClient(app) as client:
            payload = {"chatbot_id": str(chatbot_id), "message": "What is the answer?"}
            assert client.post("/chat", json=payload).status_code == 401
            headers = {"Authorization": "Bearer test-service-token"}
            result = client.post("/chat", json=payload, headers=headers)
            assert result.status_code == 200
            assert result.json()["answer"] == "The answer is 42"
            assert len(result.json()["sources"]) == 1
            payload["chatbot_id"] = str(uuid.uuid4())
            assert client.post("/chat", json=payload, headers=headers).status_code == 404
            assert client.post("/v1/auth/register", json={}, headers=headers).status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_agent_executes_multiple_steps(monkeypatch):
    calls = 0

    class FakeModel:
        def bind_tools(self, tools):
            assert tools[0].name == "current_utc_time"
            return self

        async def ainvoke(self, messages):
            nonlocal calls
            calls += 1
            if calls == 1:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "current_utc_time", "args": {}, "id": "call-1"}],
                )
            assert any(message.type == "tool" for message in messages)
            return AIMessage(content="Done")

    async def fake_tools():
        return [], ""

    monkeypatch.setattr(agent, "load_tools_and_resources", fake_tools)
    monkeypatch.setattr(agent, "get_chat_model", lambda **kwargs: FakeModel())
    answer, used = asyncio.run(
        agent.generate_answer(message="What time is it?", history=[], context="")
    )
    assert answer == "Done"
    assert used == ["current_utc_time"]
    assert calls == 2


def test_retrieval_uses_only_tenant_chunks_and_score_threshold(monkeypatch):
    chatbot_id = uuid.uuid4()
    file_id = uuid.uuid4()
    chunk_id = uuid.uuid4()
    monkeypatch.setattr(knowledge, "OPENSEARCH_ENDPOINT", "https://example.aoss.amazonaws.com")
    monkeypatch.setattr(
        knowledge, "get_embeddings", lambda: SimpleNamespace(embed_query=lambda query: [0.1, 0.2])
    )

    def fake_search(**kwargs):
        assert kwargs["chatbot_id"] == str(chatbot_id)
        return [
            SearchResult(point_id="owned", score=0.91, payload={}),
            SearchResult(point_id="foreign", score=0.98, payload={}),
            SearchResult(point_id="low", score=0.1, payload={}),
        ]

    monkeypatch.setattr(knowledge, "search", fake_search)

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

    monkeypatch.setattr(knowledge, "SessionLocal", FakeSession)

    def fake_chunks(session, *, chatbot_id: uuid.UUID, point_ids: list[str]):
        assert point_ids == ["owned", "foreign", "low"]
        return [
            SimpleNamespace(
                vector_document_id="owned",
                chunk_text="Policy: 30 days",
                id=chunk_id,
                file_id=file_id,
                chunk_metadata={"page": 2},
            ),
            SimpleNamespace(
                vector_document_id="low",
                chunk_text="Irrelevant",
                id=uuid.uuid4(),
                file_id=file_id,
                chunk_metadata={},
            ),
        ]

    monkeypatch.setattr(knowledge, "get_chunks_by_point_ids", fake_chunks)
    context, sources = knowledge.retrieve(chatbot_id, "What is the policy?")
    assert context == "[1] Policy: 30 days"
    assert [(source.file_id, source.chunk_id, source.page) for source in sources] == [
        (file_id, chunk_id, 2)
    ]


def test_calculator_rejects_code_and_unbounded_operations():
    assert calculate.invoke({"expression": "(10 + 5) / 3"}) == "5"
    for expression in ("__import__('os').getcwd()", "2 ** 100", "1 / 0"):
        try:
            calculate.invoke({"expression": expression})
        except ValueError:
            pass
        else:
            raise AssertionError(f"Unsafe expression accepted: {expression}")


def test_failed_ingestion_job_can_be_requeued(monkeypatch):
    chatbot_id, file_id, job_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    job = SimpleNamespace(
        id=job_id,
        chatbot_id=chatbot_id,
        file_id=file_id,
        status="failed",
        error_message="queue failed",
        retry_count=2,
    )
    file = SimpleNamespace(
        id=file_id,
        chatbot_id=chatbot_id,
        s3_key="private/key.pdf",
        file_extension="pdf",
        deleted_at=None,
    )

    class FakeSession:
        def get(self, model, key):
            return job if key == job_id else SimpleNamespace(status="active", deleted_at=None)

        def add(self, value):
            assert value is job

        def commit(self):
            pass

    sent = []
    monkeypatch.setattr(knowledge_api, "get_file", lambda session, key: file)
    monkeypatch.setattr(knowledge_api, "enqueue_job", sent.append)
    result = knowledge_api.retry_job(FakeSession(), chatbot_id, job_id)
    assert result["status"] == "queued"
    assert job.retry_count == 0
    assert sent[0]["file_id"] == str(file_id)


def test_opensearch_query_filters_tenant_at_vector_index(monkeypatch):
    recorded = {}

    class FakeIndices:
        def exists(self, *, index):
            return True

    class FakeClient:
        indices = FakeIndices()

        def search(self, *, index, body):
            recorded.update(body)
            return {
                "hits": {
                    "hits": [{"_id": "point-1", "_score": 0.8, "_source": {"chunk_id": "chunk-1"}}]
                }
            }

    monkeypatch.setattr(vector_store, "get_client", lambda: FakeClient())
    result = vector_store.search(query_vector=[0.1, 0.2], chatbot_id="tenant-1", limit=3)
    assert recorded["query"]["knn"]["vector"]["filter"] == {"term": {"chatbot_id": "tenant-1"}}
    assert recorded["_source"] == {"excludes": ["vector"]}
    assert result[0].point_id == "point-1"
