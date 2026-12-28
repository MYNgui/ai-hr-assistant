from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .models import Status


class EmployeeWrite(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    employee_id: str = Field(max_length=32, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr = Field(max_length=254)
    phone_number: str | None = Field(None, pattern=r"^\+?[0-9][0-9 ().-]{5,28}$")
    department: str = Field(min_length=1, max_length=80)
    job_position: str = Field(min_length=1, max_length=100)
    date_joined: date
    employment_status: Status

    @field_validator("employee_id")
    @classmethod
    def normalize_id(cls, value: str) -> str:
        return value.upper()

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class EmployeeRead(EmployeeWrite):
    model_config = ConfigDict(from_attributes=True)
    id: int
