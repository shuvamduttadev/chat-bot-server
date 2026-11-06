from fastapi.testclient import TestClient

from app.main import app
from app.services import bedrock


def test_list_available_models_paginates_and_returns_names_and_ids(monkeypatch):
    class BedrockClient:
        def __init__(self):
            self.requests = []

        def list_foundation_models(self, **kwargs):
            self.requests.append(kwargs)
            if "nextToken" not in kwargs:
                return {
                    "modelSummaries": [
                        {"modelName": "Model One", "modelId": "provider.model-one"}
                    ],
                    "nextToken": "next-page",
                }
            return {
                "modelSummaries": [
                    {"modelName": "Model Two", "modelId": "provider.model-two"}
                ]
            }

    client = BedrockClient()
    monkeypatch.setattr(bedrock, "AWS_REGION", "ap-south-1")
    monkeypatch.setattr("app.services.bedrock.boto3.client", lambda service, region_name: client)

    assert bedrock.list_available_models() == [
        {"model_name": "Model One", "model_id": "provider.model-one"},
        {"model_name": "Model Two", "model_id": "provider.model-two"},
    ]
    assert client.requests == [{}, {"nextToken": "next-page"}]


def test_bedrock_models_endpoint_returns_model_names_and_ids(monkeypatch):
    models = [{"model_name": "Model One", "model_id": "provider.model-one"}]
    monkeypatch.setattr(bedrock, "list_available_models", lambda: models)

    with TestClient(app) as client:
        response = client.get("/v1/bedrock/models")

    assert response.status_code == 200
    assert response.json() == models
