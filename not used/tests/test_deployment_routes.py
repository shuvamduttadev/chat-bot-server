from fastapi.testclient import TestClient

from app.main import app
from app.services import deployment


def test_deployment_routes_require_separate_token(monkeypatch):
    monkeypatch.delenv("DEPLOY_API_ENABLED", raising=False)
    monkeypatch.setenv("DEPLOY_ADMIN_TOKEN", "admin")
    with TestClient(app) as client:
        assert client.post("/deploy", json={}).status_code == 404
    monkeypatch.setenv("DEPLOY_API_ENABLED", "true")
    with TestClient(app) as client:
        assert client.post("/deploy", json={}).status_code == 401
        assert (
            client.post("/deploy", headers={"Authorization": "Bearer wrong"}, json={}).status_code
            == 401
        )


def test_deploy_route_passes_options_to_service(monkeypatch):
    monkeypatch.setenv("DEPLOY_API_ENABLED", "true")
    monkeypatch.setenv("DEPLOY_ADMIN_TOKEN", "admin")
    calls = []
    monkeypatch.setattr(
        deployment,
        "start_job",
        lambda operation, request: calls.append((operation, request)) or {"job_id": "job"},
    )
    with TestClient(app) as client:
        response = client.post(
            "/deploy",
            headers={"Authorization": "Bearer admin"},
            json={"stack": "my-stack", "api_count": 3},
        )
    assert response.status_code == 202
    assert calls[0][0] == "deploy"
    assert calls[0][1].stack == "my-stack"
    assert calls[0][1].api_count == 3


def test_destroy_requires_exact_stack_confirmation(monkeypatch):
    monkeypatch.setenv("DEPLOY_API_ENABLED", "true")
    monkeypatch.setenv("DEPLOY_ADMIN_TOKEN", "admin")
    monkeypatch.setattr(
        deployment, "_outputs", lambda *args: (_ for _ in ()).throw(AssertionError("AWS called"))
    )
    with TestClient(app) as client:
        response = client.post(
            "/destoy",
            headers={"Authorization": "Bearer admin"},
            json={"stack": "my-stack", "confirm": "different"},
        )
    assert response.status_code == 400


def test_deploy_validates_then_publishes_and_applies_stack(monkeypatch):
    calls = []
    cf = type(
        "CloudFormation", (), {"validate_template": lambda self, **kwargs: calls.append("validate")}
    )()
    session = type("Session", (), {"client": lambda self, name: cf})()
    monkeypatch.setattr(deployment.boto3, "Session", lambda **kwargs: session)
    monkeypatch.setattr(deployment, "_image_uri", lambda *args: "image-uri")
    monkeypatch.setattr(deployment, "_publish_image", lambda *args: calls.append("publish"))
    monkeypatch.setattr(deployment, "_apply_stack", lambda *args: calls.append("apply"))
    monkeypatch.setattr(deployment, "_outputs", lambda *args: {"InternalApiUrl": "http://example"})
    result = deployment.deploy(
        deployment.DeploymentRequest(stack="my-stack", api_count=3),
        lambda step, percent: None,
    )
    assert calls == ["validate", "publish", "apply"]
    assert result["outputs"]["InternalApiUrl"] == "http://example"


def test_destroy_empties_bucket_before_stack_delete(monkeypatch):
    calls = []
    waiter = type("Waiter", (), {"wait": lambda self, **kwargs: calls.append("wait")})()
    cf = type(
        "CloudFormation",
        (),
        {
            "delete_stack": lambda self, **kwargs: calls.append("delete"),
            "get_waiter": lambda self, name: waiter,
        },
    )()
    ecr = type("Ecr", (), {"delete_repository": lambda self, **kwargs: calls.append("ecr")})()
    session = type(
        "Session", (), {"client": lambda self, name: cf if name == "cloudformation" else ecr}
    )()
    monkeypatch.setattr(deployment.boto3, "Session", lambda **kwargs: session)
    monkeypatch.setattr(deployment, "_outputs", lambda *args: {"DocumentsBucketName": "documents"})
    monkeypatch.setattr(deployment, "_empty_bucket", lambda *args: calls.append("empty"))
    deployment.destroy(
        deployment.DestroyRequest(stack="my-stack", confirm="my-stack"),
        lambda step, percent: None,
    )
    assert calls == ["empty", "delete", "wait", "ecr"]


def test_status_reports_background_success_and_failure(monkeypatch):
    monkeypatch.setattr(deployment._EXECUTOR, "submit", lambda function, *args: function(*args))
    monkeypatch.setattr(deployment, "deploy", lambda request, progress: {"stack": request.stack})
    succeeded = deployment.start_job("deploy", deployment.DeploymentRequest())
    assert deployment.status(succeeded["job_id"])["status"] == "succeeded"
    assert deployment.status(succeeded["job_id"])["progress_percent"] == 100

    def fail(request, progress):
        progress("applying_stack", 60)
        raise RuntimeError("stack failed")

    monkeypatch.setattr(deployment, "deploy", fail)
    failed = deployment.start_job("deploy", deployment.DeploymentRequest())
    assert deployment.status(failed["job_id"])["status"] == "failed"
    assert deployment.status(failed["job_id"])["error"] == "stack failed"


def test_infrastructure_and_status_routes_require_deployment_token(monkeypatch):
    monkeypatch.setenv("DEPLOY_API_ENABLED", "true")
    monkeypatch.setenv("DEPLOY_ADMIN_TOKEN", "admin")
    monkeypatch.setattr(deployment, "infrastructure", lambda stack, region: {"stack": stack})
    monkeypatch.setattr(deployment, "status", lambda job_id=None: {"status": "running"})
    with TestClient(app) as client:
        assert client.get("/infrastructure").status_code == 401
        headers = {"Authorization": "Bearer admin"}
        assert client.get("/infrastructure", headers=headers).json()["stack"] == "chatbot-ai"
        assert client.get("/status", headers=headers).json()["status"] == "running"
