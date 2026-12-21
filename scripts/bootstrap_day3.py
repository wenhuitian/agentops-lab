#!/usr/bin/env python3
"""Create a local Day 3 database with safe, non-secret demo records."""
import sys
from pathlib import Path

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.config import Settings
from backend.app.db.models import Project, ProjectMember, Run, User
from backend.app.db.session import create_engine_from_settings, create_session_factory


def main() -> int:
    settings = Settings()
    engine = create_engine_from_settings(settings)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        alice = session.scalar(select(User).where(User.subject == "demo-alice"))
        if alice is None:
            alice = User(subject="demo-alice", display_name="Demo Alice")
            session.add(alice)
            session.flush()

        project = session.scalar(select(Project).where(Project.name == "AgentOps Demo"))
        if project is None:
            project = Project(name="AgentOps Demo", owner_user_id=alice.id)
            session.add(project)
            session.flush()
            session.add(ProjectMember(project_id=project.id, user_id=alice.id, role="owner"))
            session.add(Run(project_id=project.id, run_key="demo-run-001", status="completed"))
        session.commit()
        print(f"Seeded project_id={project.id} subject={alice.subject}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
