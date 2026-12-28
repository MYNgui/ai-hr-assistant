from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import LeaveType, State


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LeavePeriod(Input):
    leave_type: LeaveType
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot precede start date.")
        if self.start_date.year != self.end_date.year:
            raise ValueError("Split requests at the end of the calendar year.")
        if not 1900 <= self.start_date.year <= 9998:
            raise ValueError("Year out of range.")
        return self


class Application(LeavePeriod):
    reason: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]+$")


class Review(Input):
    status: Literal["approved", "rejected"]
    comment: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def rejection_reason(self):
        if self.status == "rejected" and not self.comment:
            raise ValueError("Please explain the rejection.")
        return self


class Quota(Input):
    days: int = Field(ge=0, le=366, strict=True)


class Balance(BaseModel):
    leave_type: LeaveType
    entitlement: int
    approved: int
    pending: int
    available: int


class RequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    leave_type: LeaveType
    start_date: date
    end_date: date
    days: int
    reason: str
    status: State
    created_at: datetime
    reviewer_email: str | None
    reviewed_at: datetime | None
    comment: str | None
