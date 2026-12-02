from pydantic import BaseModel, Field, model_validator
from datetime import date


class ProjectCreate(BaseModel):
    project_id: str
    name: str = Field(min_length=1, max_length=100)
    manager_user_id: str
    start_date: date
    end_date: date
    status: str

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date")
        return self


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    manager_user_id: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: str | None = None


class ProjectResponse(BaseModel):
    project_id: str
    name: str
    manager_user_id: str
    start_date: date
    end_date: date
    status: str