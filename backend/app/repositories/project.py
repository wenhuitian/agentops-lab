from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import Project, ProjectMember, Run, User


class ProjectRepository:
    def list_for_subject(self, session: Session, subject: str) -> list[tuple[Project, str]]:
        statement = (
            select(Project, ProjectMember.role)
            .join(ProjectMember, ProjectMember.project_id == Project.id)
            .join(User, User.id == ProjectMember.user_id)
            .where(User.subject == subject, User.is_active.is_(True))
            .order_by(Project.id)
        )
        return list(session.execute(statement).all())

    def get_project(self, session: Session, project_id: int) -> Project | None:
        return session.get(Project, project_id)

    def role_for_subject(self, session: Session, project_id: int, subject: str) -> str | None:
        statement = (
            select(ProjectMember.role)
            .join(User, User.id == ProjectMember.user_id)
            .where(
                ProjectMember.project_id == project_id,
                User.subject == subject,
                User.is_active.is_(True),
            )
        )
        return session.scalar(statement)

    def list_runs(self, session: Session, project_id: int) -> list[Run]:
        statement = select(Run).where(Run.project_id == project_id).order_by(Run.id)
        return list(session.scalars(statement))


    def get_run(self, session: Session, project_id: int, run_id: int) -> Run | None:
        statement = select(Run).where(Run.project_id == project_id, Run.id == run_id)
        return session.scalar(statement)
