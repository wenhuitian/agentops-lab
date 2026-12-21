from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.models import Base, Project, ProjectMember, Run, User
from backend.app.main import create_app


def parse_sse(body: str) -> list[tuple[str, dict[str, object]]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = block.splitlines()
        event = next(line.removeprefix("event: ") for line in lines if line.startswith("event:"))
        data = next(line.removeprefix("data: ") for line in lines if line.startswith("data:"))
        events.append((event, json.loads(data)))
    return events


def make_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'day5-sse.sqlite'}",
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
    return TestClient(app)


def test_trace_sse_exposes_nodes_without_breaking_result(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/v1/projects/1/diagnosis/stream",
            headers={"Authorization": "Bearer alice-secret"},
            json={
                "run_id": 1,
                "question": "为什么模型请求超时？",
                "thread_id": "trace-http",
                "include_trace": True,
            },
        )
    events = parse_sse(response.text)
    names = [event for event, _ in events]
    assert names[0] == "start"
    assert "state" in names
    assert names[-2:] == ["result", "done"]
    assert events[-1][1]["status"] == "diagnosed"


def test_budget_sse_stops_before_model_output(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/v1/projects/1/diagnosis/stream",
            headers={"Authorization": "Bearer alice-secret"},
            json={
                "run_id": 1,
                "question": "为什么模型请求超时？",
                "thread_id": "budget-http",
                "token_budget": 1,
            },
        )
    events = parse_sse(response.text)
    assert [event for event, _ in events] == ["start", "error", "done"]
    assert events[1][1]["code"] == "TOKEN_BUDGET_EXCEEDED"
    assert events[2][1]["status"] == "degraded"
