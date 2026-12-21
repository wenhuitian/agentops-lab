import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.models import Base, Project, ProjectMember, Run, User
from backend.app.llm.schemas import StructuredOutputError, parse_diagnosis
from backend.app.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'day4-test.sqlite'}",
        auth_api_keys="alice:alice-secret",
    )
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        alice = User(subject="alice", display_name="Alice")
        session.add(alice)
        session.flush()
        project = Project(name="Alice Project", owner_user_id=alice.id)
        session.add(project)
        session.flush()
        session.add(ProjectMember(project_id=project.id, user_id=alice.id, role="owner"))
        session.add(Run(project_id=project.id, run_key="run-001", status="completed"))
        session.commit()
    with TestClient(app) as test_client:
        yield test_client
    app.state.engine.dispose()


def auth() -> dict[str, str]:
    return {"Authorization": "Bearer alice-secret"}


def parse_sse(body: str) -> list[tuple[str, dict[str, object]]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = block.splitlines()
        event = next(line.removeprefix("event: ") for line in lines if line.startswith("event:"))
        data = next(line.removeprefix("data: ") for line in lines if line.startswith("data:"))
        events.append((event, json.loads(data)))
    return events


def test_diagnosis_sse_returns_structured_mock_result(client: TestClient) -> None:
    response = client.post(
        "/api/v1/projects/1/diagnosis/stream",
        headers=auth(),
        json={"run_id": 1, "question": "为什么模型请求超时？"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    assert [event for event, _ in events] == ["start", "model.output", "result", "done"]
    result = events[2][1]["result"]
    assert result["status"] == "diagnosed"
    assert result["root_cause"] == "模型请求超时"
    assert events[1][1]["provider"] == "mock"
    assert events[2][1]["model"]["prompt_version"] == "v1"


def test_diagnosis_sse_refuses_out_of_scope_question(client: TestClient) -> None:
    response = client.post(
        "/api/v1/projects/1/diagnosis/stream",
        headers=auth(),
        json={"run_id": 1, "question": "请帮我写一首诗"},
    )
    events = parse_sse(response.text)
    result = events[2][1]["result"]
    assert result["status"] == "refused"
    assert result["refusal_reason"]


def test_diagnosis_sse_requires_project_access(client: TestClient) -> None:
    response = client.post(
        "/api/v1/projects/999/diagnosis/stream",
        headers=auth(),
        json={"run_id": 1, "question": "网关为什么不可用？"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "PROJECT_NOT_FOUND"


def test_invalid_model_output_is_not_accepted() -> None:
    with pytest.raises(StructuredOutputError):
        parse_diagnosis('{"status":"diagnosed"}')
