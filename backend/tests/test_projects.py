from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.models import Base, Project, ProjectMember, Run, User
from backend.app.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "day3-test.sqlite"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        auth_api_keys="alice:alice-secret,bob:bob-secret",
    )
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        alice = User(subject="alice", display_name="Alice")
        bob = User(subject="bob", display_name="Bob")
        session.add_all([alice, bob])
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


def bearer(secret: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {secret}"}


def test_project_list_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/projects", headers={"X-Request-ID": "auth-001"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "HTTP_401"
    assert response.json()["error"]["request_id"] == "auth-001"


def test_authorized_user_can_list_project_and_runs(client: TestClient) -> None:
    response = client.get("/api/v1/projects", headers=bearer("alice-secret"))
    assert response.status_code == 200
    project = response.json()[0]
    assert project["name"] == "Alice Project"
    assert project["role"] == "owner"

    runs = client.get(
        f"/api/v1/projects/{project['id']}/runs",
        headers=bearer("alice-secret"),
    )
    assert runs.status_code == 200
    assert runs.json()[0]["run_key"] == "run-001"


def test_non_member_is_forbidden_before_resource_access(client: TestClient) -> None:
    projects = client.get("/api/v1/projects", headers=bearer("alice-secret"))
    project_id = projects.json()[0]["id"]
    response = client.get(
        f"/api/v1/projects/{project_id}",
        headers={**bearer("bob-secret"), "X-Request-ID": "auth-403-001"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PROJECT_FORBIDDEN"
    assert response.json()["error"]["request_id"] == "auth-403-001"


def test_unknown_project_is_not_found(client: TestClient) -> None:
    response = client.get("/api/v1/projects/9999", headers=bearer("alice-secret"))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "PROJECT_NOT_FOUND"


def test_readiness_requires_migrated_database_when_configured(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'unmigrated.sqlite'}",
        readiness_require_database=True,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        response = test_client.get("/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["database"]["status"] == "error"
    app.state.engine.dispose()
