
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class EmployeeCreate(BaseModel):
    engineer_id: str = Field(min_length=1)
    employee_number: str = Field(min_length=1)
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    department: str = Field(..., min_length=1, max_length=100)
    active: bool = True


class EmployeeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    department: str | None = Field(default=None, min_length=1, max_length=100)
    active: bool | None = None


class EmployeeResponse(BaseModel):
    engineer_id: str
    employee_number: str
    name: str
    email: EmailStr
    department: str
    active: bool
    cognito_user_id: str | None = None
    created_at: datetime
    updated_at: datetime
