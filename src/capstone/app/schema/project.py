
from pydantic import BaseModel, Field, model_validator, ConfigDict, StrictStr
from datetime import date
from enum import Enum


class ProjectStatus(str, Enum):
    ACTIVE = "Active"
    COMPLETED = "Completed"
    ON_HOLD = "On Hold"
    CANCELLED = "Cancelled"


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: StrictStr
    name: StrictStr = Field(min_length=1, max_length=100)
    manager_id: StrictStr
    start_date: date
    end_date: date
    status: ProjectStatus

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date")
        return self


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: StrictStr | None = Field(default=None, min_length=1, max_length=100)
    manager_id: StrictStr | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: ProjectStatus | None = None


class ProjectResponse(BaseModel):
    project_id: str
    name: str
    manager_id: str
    start_date: date
    end_date: date
    status: ProjectStatus
