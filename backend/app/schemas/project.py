from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    owner_user_id: int
    role: Literal["owner", "admin", "editor", "viewer"]
    created_at: datetime


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    run_key: str
    status: str
    created_at: datetime
