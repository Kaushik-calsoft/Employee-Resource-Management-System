
from pydantic import BaseModel, EmailStr, Field


class ManagerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    manager_email: EmailStr


class ManagerResponse(BaseModel):
    manager_id: str
    name: str
    manager_email: EmailStr
    cognito_user_id: str
    created_at: str
    updated_at: str
