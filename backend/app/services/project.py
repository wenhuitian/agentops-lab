from sqlalchemy.orm import Session

from backend.app.auth import Principal
from backend.app.db.models import Project, Run
from backend.app.errors import AppError
from backend.app.repositories.project import ProjectRepository


class ProjectService:
    def __init__(self, repository: ProjectRepository | None = None) -> None:
        self.repository = repository or ProjectRepository()

    def list_projects(self, session: Session, principal: Principal) -> list[dict[str, object]]:
        return [
            self._project_payload(project, role)
            for project, role in self.repository.list_for_subject(session, principal.subject)
        ]

    def get_project(self, session: Session, project_id: int, principal: Principal) -> dict[str, object]:
        project = self._authorized_project(session, project_id, principal)
        role = self.repository.role_for_subject(session, project_id, principal.subject)
        return self._project_payload(project, role or "viewer")

    def list_runs(self, session: Session, project_id: int, principal: Principal) -> list[dict[str, object]]:
        self._authorized_project(session, project_id, principal)
        return [self._run_payload(run) for run in self.repository.list_runs(session, project_id)]

    def _authorized_project(self, session: Session, project_id: int, principal: Principal) -> Project:
        project = self.repository.get_project(session, project_id)
        if project is None:
            raise AppError("PROJECT_NOT_FOUND", "项目不存在", status_code=404)
        if self.repository.role_for_subject(session, project_id, principal.subject) is None:
            raise AppError("PROJECT_FORBIDDEN", "无权访问该项目", status_code=403)
        return project

    @staticmethod
    def _project_payload(project: Project, role: str) -> dict[str, object]:
        return {
            "id": project.id,
            "name": project.name,
            "owner_user_id": project.owner_user_id,
            "role": role,
            "created_at": project.created_at,
        }

    @staticmethod
    def _run_payload(run: Run) -> dict[str, object]:
        return {
            "id": run.id,
            "project_id": run.project_id,
            "run_key": run.run_key,
            "status": run.status,
            "created_at": run.created_at,
        }
