from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .models import Base, Employee, Status


class Role(StrEnum):
    admin = "admin"
    hr = "hr"
    employee = "employee"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role <> 'employee' OR employee_id IS NOT NULL",
                        name="ck_employee_link"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="user_role", native_enum=False, create_constraint=True)
    )
    is_active: Mapped[bool] = mapped_column(default=True)
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", name="fk_user_employee", ondelete="RESTRICT"), unique=True
    )
    employee: Mapped[Employee | None] = relationship(lazy="joined")

    @property
    def enabled(self) -> bool:
        return self.is_active and (
            self.employee is None or self.employee.employment_status == Status.active
        )


class LoginSession(Base):
    __tablename__ = "login_sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
