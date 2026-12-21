from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health_is_liveness_only() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "agentops-api"
    assert response.headers["X-Request-ID"]


def test_ready_reports_required_local_checks() -> None:
    response = client.get("/ready", headers={"X-Request-ID": "day2-test-001"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["request_id"] == "day2-test-001"
    assert body["checks"]["mock_data"]["status"] == "ok"
    assert body["checks"]["database"]["status"] == "skipped"
    assert body["checks"]["model_provider"]["status"] == "skipped"
    assert response.headers["X-Request-ID"] == "day2-test-001"


def test_meta_exposes_day4_boundary() -> None:
    response = client.get("/api/v1/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["stage"] == "day-4-model-sse"
    assert body["data_boundary"] == "local-persistence-and-mock-model"
    assert "metadata" in body["capabilities"]
    assert "project-access" in body["capabilities"]
    assert "run-access" in body["capabilities"]
    assert "structured-diagnosis" in body["capabilities"]
    assert "sse-diagnosis-stream" in body["capabilities"]


def test_unknown_route_uses_unified_error_shape() -> None:
    response = client.get("/does-not-exist", headers={"X-Request-ID": "error-test-001"})
    assert response.status_code == 404
    body = response.json()["error"]
    assert body["code"] == "HTTP_404"
    assert body["request_id"] == "error-test-001"
    assert response.headers["X-Request-ID"] == "error-test-001"


def test_invalid_request_id_is_replaced() -> None:
    response = client.get("/health", headers={"X-Request-ID": "contains spaces"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] != "contains spaces"
    assert len(response.headers["X-Request-ID"]) == 36
