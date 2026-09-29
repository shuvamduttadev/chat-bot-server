import uuid

from fastapi.testclient import TestClient

from app.api.v1.deps import get_current_user_id
from app.db.session import get_session
from app.main import app
from app.services.auth_services import create_user
from app.services.chatbot_services import create_chatbot


def test_file_upload_list_delete(session, monkeypatch):
    user = create_user(session, "upload@example.com", "securePassword123")
    bot = create_chatbot(session, user_id=user.id, name="Upload")
    jobs = []
    monkeypatch.setattr(
        "app.api.v1.endpoints.chatbot_file.upload_fileobj", lambda **kw: "https://example.com/file"
    )
    monkeypatch.setattr("app.api.v1.endpoints.chatbot_file.enqueue_job", jobs.append)
    signed_keys = []
    monkeypatch.setattr(
        "app.api.v1.endpoints.chatbot_file.create_download_url",
        lambda **kw: signed_keys.append(kw["key"]) or "https://signed.example/file",
    )
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_current_user_id] = lambda: user.id
    try:
        with TestClient(app) as client:
            uploaded = client.post(
                "/v1/chatbot/files/upload",
                data={"chatbot_id": str(bot.id)},
                files=[("files", ("sample.txt", b"hello", "text/plain"))],
            )
            assert uploaded.status_code == 200, uploaded.text
            file_id = uploaded.json()["data"]["files"][0]["file_id"]
            assert jobs[0]["file_id"] == file_id
            listed = client.get(f"/v1/chatbot/files/{bot.id}")
            assert listed.status_code == 200, listed.text
            assert listed.json()["data"][0]["file_size"] == 5
            download_path = f"/v1/chatbot/files/{bot.id}/{file_id}/download"
            signed = client.get(download_path)
            assert signed.status_code == 200, signed.text
            assert signed.json()["data"]["expires_in"] == 300
            assert signed_keys == [jobs[0]["s3_key"]]
            app.dependency_overrides[get_current_user_id] = lambda: uuid.uuid4()
            assert client.get(download_path).status_code == 404
            assert len(signed_keys) == 1
            app.dependency_overrides[get_current_user_id] = lambda: user.id
            deleted = client.delete(f"/v1/chatbot/files/{bot.id}/{file_id}")
            assert deleted.status_code == 200, deleted.text
            assert deleted.json()["data"]["status"] == "deleted"
            assert client.get(f"/v1/chatbot/files/{bot.id}").json()["data"] == []
            assert client.get(download_path).status_code == 404
    finally:
        app.dependency_overrides.clear()
