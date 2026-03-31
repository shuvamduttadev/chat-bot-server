from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_root_returns_status():
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "service" in payload


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert "time" in data
