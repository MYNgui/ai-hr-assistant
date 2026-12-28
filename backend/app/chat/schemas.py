from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


from ..leave.models import LeaveType
from ..leave.schemas import Application, Input


class Prompt(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    provider: Literal["demo", "openai"] = "demo"
    message: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]+$")
    conversation_id: UUID | None = None
    revision: int = Field(default=0, ge=0)


class Summary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    revision: int
    updated_at: datetime


class Inbox(BaseModel):
    self_service: bool
    provider: Literal["demo", "openai"]
    model: str
    conversations: list[Summary]


class Source(BaseModel):
    filename: str
    number: int
    page: int | None
    text: str


class LeaveDraft(Input):
    leave_type: LeaveType | None = None
    start_date: date | None = None
    end_date: date | None = None
    reason: str | None = Field(default=None, max_length=500, pattern=r"^[^\x00]*$")


class ToolResult(BaseModel):
    name: Literal["get_my_profile", "get_leave_balance", "check_leave_eligibility", "prepare_leave"]
    state: Literal["info", "draft", "ready", "cancelled", "submitted"] = "info"
    draft: LeaveDraft | None = None
    token: UUID | None = None
    expires_at: datetime | None = None
    days: int | None = None
    available: int | None = None
    request_id: int | None = None
    employee_id: int | None = None


class Decision(Input):
    token: UUID
    action: Literal["review", "confirm", "cancel"]
    application: Application | None = None


class TurnRead(BaseModel):
    tool: ToolResult | None
    sources: list[Source]
    model_config = ConfigDict(from_attributes=True)
    number: int
    question: str
    answer: str
    model: str
    created_at: datetime
