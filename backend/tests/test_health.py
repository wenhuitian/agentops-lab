from fastapi.testclient import TestClient

from backend.app.main import app


def test_health() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_meta_marks_mock_boundary() -> None:
    response = TestClient(app).get("/api/v1/meta")
    assert response.status_code == 200
    assert response.json()["data_boundary"] == "mock-data-only"
