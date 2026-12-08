from pydantic import BaseModel, Field


class ManagerCreate(BaseModel):
    manager_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=100)
    manager_email: str = Field(min_length=1)


class ManagerResponse(BaseModel):
    manager_id: str
    name: str
    cognito_user_id: str