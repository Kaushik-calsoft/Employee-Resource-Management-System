from pydantic import BaseModel, Field
from datetime import datetime


class EmployeeCreate(BaseModel):
    engineer_id: str = Field(min_length=1)
    employee_number: str = Field(min_length=1)
    name: str = Field(..., min_length=1, max_length=100)
    department: str = Field(..., min_length=1, max_length=100)
    active: bool = True
    role: str = "Engineer"


class EmployeeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    department: str | None = Field(default=None, min_length=1, max_length=100)
    active: bool | None = None
    role: str | None = None


class EmployeeResponse(BaseModel):
    engineer_id: str
    employee_number: str
    name: str
    department: str
    active: bool
    role: str
    created_at: datetime
    updated_at: datetime