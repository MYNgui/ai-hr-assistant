from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..accounts import User
from ..models import Base, Employee


class LeaveType(StrEnum):
    annual = "annual"
    medical = "medical"
    advanced = "advanced"


class State(StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


kind = Enum(LeaveType, name="leave_type", native_enum=False, create_constraint=True)


class Entitlement(Base):
    __tablename__ = "leave_entitlements"
    __table_args__ = (CheckConstraint("days BETWEEN 0 AND 366", name="ck_quota_days"),)

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", name="fk_quota_employee"), primary_key=True
    )
    year: Mapped[int] = mapped_column(primary_key=True)
    leave_type: Mapped[LeaveType] = mapped_column(kind, primary_key=True)
    days: Mapped[int]


class LeaveRequest(Base):
    __tablename__ = "leave_requests"
    __table_args__ = (
        CheckConstraint("end_date >= start_date AND days > 0", name="ck_request_dates"),
        CheckConstraint(
            "(status = 'pending' AND reviewed_by IS NULL AND reviewed_at IS NULL) OR "
            "(status <> 'pending' AND reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_review_state",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", name="fk_request_employee"), index=True
    )
    employee: Mapped[Employee] = relationship()
    leave_type: Mapped[LeaveType] = mapped_column(kind)
    start_date: Mapped[date] = mapped_column(index=True)
    end_date: Mapped[date]
    days: Mapped[int]
    reason: Mapped[str] = mapped_column(String(500))
    status: Mapped[State] = mapped_column(
        Enum(State, name="leave_state", native_enum=False, create_constraint=True),
        default=State.pending,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewer: Mapped[User | None] = relationship()
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    comment: Mapped[str | None] = mapped_column(String(500))

    @property
    def employee_name(self) -> str:
        return self.employee.full_name

    @property
    def employee_code(self) -> str:
        return self.employee.employee_id

    @property
    def reviewer_email(self) -> str | None:
        return self.reviewer.email if self.reviewer else None
