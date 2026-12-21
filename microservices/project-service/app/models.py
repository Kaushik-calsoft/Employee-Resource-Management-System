
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProjectStatus = Literal["Active", "Completed", "On Hold"]


class ProjectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    project_name: str = Field(
        min_length=1,
        max_length=100,
    )
    manager_id: str | None = Field(
        default=None,
        min_length=1,
    )
    status: ProjectStatus = "Active"
    start_date: date
    end_date: date


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    project_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )
    manager_id: str | None = Field(
        default=None,
        min_length=1,
    )
    status: ProjectStatus | None = None
    start_date: date | None = None
    end_date: date | None = None


class ProjectResponse(BaseModel):
    project_id: str
    project_name: str
    manager_id: str
    status: ProjectStatus
    start_date: date
    end_date: date
