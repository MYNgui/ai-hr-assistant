from datetime import date
from enum import StrEnum

from sqlalchemy import Enum, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Status(StrEnum):
    active = "active"
    inactive = "inactive"


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = (
        UniqueConstraint("employee_id", name="uq_employees_employee_id"),
        UniqueConstraint("email", name="uq_employees_email"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[str] = mapped_column(String(32))
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    phone_number: Mapped[str | None] = mapped_column(String(30))
    department: Mapped[str] = mapped_column(String(80))
    job_position: Mapped[str] = mapped_column(String(100))
    date_joined: Mapped[date]
    employment_status: Mapped[Status] = mapped_column(
        Enum(Status, name="employment_status", native_enum=False, create_constraint=True)
    )
