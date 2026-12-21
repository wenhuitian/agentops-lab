from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.models import Base, Project, ProjectMember, Run, User
from backend.app.main import create_app
from backend.app.tools.errors import ToolExecutionError
from backend.app.tools.gateway import ToolGateway
from backend.app.tools.http_provider import HttpRunDataProvider
from backend.app.tools.mock_provider import MockRunDataProvider
from backend.app.tools.provider import RunDataProviderUnavailable


def gateway(provider: Any | None = None, *, allowed_tools: set[str] | None = None) -> ToolGateway:
    return ToolGateway(provider or MockRunDataProvider(), allowed_tools=allowed_tools)


def execute(gw: ToolGateway, name: str, arguments: dict[str, Any], **kwargs: Any):
    return gw.execute(
        name,
        arguments,
        principal_subject="alice",
        project_id=1,
        run_id=1,
        allowed_project_id=kwargs.pop("allowed_project_id", 1),
        allowed_run_id=kwargs.pop("allowed_run_id", 1),
        **kwargs,
    )


def test_all_read_only_tools_return_traceable_evidence() -> None:
    gw = gateway()
    assert execute(gw, "get_run", {"run_id": 1}).data["source"] == "mock.fixture"
    assert execute(gw, "get_trial", {"run_id": 1, "trial_id": 1}).data["trial_id"] == 1
    assert execute(gw, "get_logs", {"run_id": 1, "limit": 10}).data["entries"]
    assert execute(gw, "compare_runs", {"base_run_id": 1, "candidate_run_id": 2}).data["differences"]
    assert all(item["trace_id"] for item in gw.audit_records)


@pytest.mark.parametrize(
    ("name", "arguments", "code"),
    [
        ("missing_tool", {}, "TOOL_NOT_FOUND"),
        ("get_logs", {"run_id": "not-an-int"}, "TOOL_INVALID_ARGUMENTS"),
        ("get_logs", {"run_id": 1, "limit": 1000}, "TOOL_INVALID_ARGUMENTS"),
    ],
)
def test_gateway_rejects_unknown_and_invalid_calls(name: str, arguments: dict[str, Any], code: str) -> None:
    with pytest.raises(ToolExecutionError) as exc_info:
        execute(gateway(), name, arguments)
    assert exc_info.value.code == code


def test_allowlist_and_resource_scope_are_enforced_before_provider() -> None:
    class ExplodingProvider(MockRunDataProvider):
        def get_run(self, **kwargs: Any) -> dict[str, Any]:
            raise AssertionError("provider must not be called")

    restricted = gateway(ExplodingProvider(), allowed_tools={"get_logs"})
    with pytest.raises(ToolExecutionError) as not_allowed:
        execute(restricted, "get_run", {"run_id": 1})
    assert not_allowed.value.code == "TOOL_NOT_ALLOWED"

    with pytest.raises(ToolExecutionError) as forbidden:
        execute(gateway(ExplodingProvider()), "get_run", {"run_id": 1}, allowed_project_id=99)
    assert forbidden.value.code == "TOOL_FORBIDDEN"

    with pytest.raises(ToolExecutionError) as empty_allowlist:
        execute(gateway(allowed_tools=set()), "get_logs", {"run_id": 1})
    assert empty_allowlist.value.code == "TOOL_NOT_ALLOWED"


def test_audit_redacts_sensitive_argument_keys() -> None:
    gw = gateway()
    with pytest.raises(ToolExecutionError):
        execute(gw, "get_run", {"run_id": 1, "api_key": "do-not-log"})
    assert gw.audit_records[0]["arguments"]["api_key"] == "[REDACTED]"


def test_provider_failures_are_classified() -> None:
    class DownProvider(MockRunDataProvider):
        def get_run(self, **kwargs: Any) -> dict[str, Any]:
            raise RunDataProviderUnavailable()

    with pytest.raises(ToolExecutionError) as exc_info:
        execute(gateway(DownProvider()), "get_run", {"run_id": 1})
    assert exc_info.value.code == "TOOL_PROVIDER_UNAVAILABLE"

    class SlowProvider(MockRunDataProvider):
        def get_run(self, **kwargs: Any) -> dict[str, Any]:
            time.sleep(2.2)
            return super().get_run(**kwargs)

    with pytest.raises(ToolExecutionError) as timeout:
        execute(gateway(SlowProvider()), "get_run", {"run_id": 1})
    assert timeout.value.code == "TOOL_TIMEOUT"


def test_http_provider_contract_parses_enveloped_payload() -> None:
    class Response:
        def read(self) -> bytes:
            return b'{"data": {"run_id": 1, "status": "completed"}}'

    provider = HttpRunDataProvider("http://example.test", opener=lambda request, timeout: Response())
    assert provider.get_run(project_id=1, run_id=1)["status"] == "completed"


def test_graph_calls_tools_and_records_tool_trace(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'day6.sqlite'}", auth_api_keys="alice:alice-secret")
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        alice = User(subject="alice", display_name="Alice")
        session.add(alice)
        session.flush()
        project = Project(name="Tools", owner_user_id=alice.id)
        session.add(project)
        session.flush()
        session.add(ProjectMember(project_id=project.id, user_id=alice.id, role="owner"))
        session.add(Run(project_id=project.id, run_key="run-001", status="completed"))
        session.commit()
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/projects/1/diagnosis/stream",
            headers={"Authorization": "Bearer alice-secret"},
            json={"run_id": 1, "question": "为什么模型请求超时？", "include_trace": True},
        )
    assert response.status_code == 200
    assert "tool_call" in response.text
    assert '"tool_count": 2' in response.text
    app.state.engine.dispose()


def test_tool_api_requires_project_run_authorization(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'day6-api.sqlite'}", auth_api_keys="alice:alice-secret")
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        user = User(subject="alice", display_name="Alice")
        session.add(user)
        session.flush()
        project = Project(name="Tools", owner_user_id=user.id)
        session.add(project)
        session.flush()
        session.add(ProjectMember(project_id=project.id, user_id=user.id, role="owner"))
        session.add(Run(project_id=project.id, run_key="run-001", status="completed"))
        session.commit()
    with TestClient(app) as client:
        ok = client.post(
            "/api/v1/projects/1/runs/1/tools/execute",
            headers={"Authorization": "Bearer alice-secret"},
            json={"tool": "get_logs", "arguments": {"run_id": 1, "limit": 5}},
        )
        bad = client.post(
            "/api/v1/projects/1/runs/1/tools/execute",
            headers={"Authorization": "Bearer alice-secret"},
            json={"tool": "drop_database", "arguments": {}},
        )
    assert ok.status_code == 200
    assert ok.json()["provider"] == "mock"
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "TOOL_NOT_FOUND"
    app.state.engine.dispose()
