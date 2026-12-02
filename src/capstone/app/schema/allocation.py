from pydantic import BaseModel, Field, model_validator
from datetime import date


class AllocationCreate(BaseModel):
    allocation_id: str
    engineer_id: str
    project_id: str
    start_date: date
    end_date: date
    allocation_percent: int = Field(ge=1, le=100)
    status: str = "Active"

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date")
        return self


class AllocationUpdate(BaseModel):
    engineer_id: str | None = None
    project_id: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    allocation_percent: int | None = Field(default=None, ge=1, le=100)
    status: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("End date cannot be earlier than start date")
        return self


class AllocationResponse(BaseModel):
    allocation_id: str
    engineer_id: str
    project_id: str
    start_date: date
    end_date: date
    allocation_percent: int
    status: str