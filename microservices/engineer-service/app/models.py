
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EngineerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    email: EmailStr
    department: str = Field(min_length=1)
    status: Literal["ACTIVE", "INACTIVE"]



class EngineerUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True,extra="forbid")

    first_name: str | None = Field(default=None, min_length=1)
    last_name: str | None = Field(default=None, min_length=1)
    department: str | None = Field(default=None, min_length=1)
    status: Literal["ACTIVE", "INACTIVE"] | None = None


class EngineerResponse(BaseModel):
    engineer_id: str
    first_name: str
    last_name: str
    email: EmailStr
    department: str
    status: Literal["ACTIVE", "INACTIVE"]