from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..accounts import User
from ..models import Employee, Status
from .models import Entitlement, LeaveRequest, LeaveType, State
from .schemas import Application, Balance, LeavePeriod, Review

DEFAULTS = {LeaveType.annual: 14, LeaveType.medical: 14, LeaveType.advanced: 3}


def workdays(start: date, end: date) -> int:
    return sum((start + timedelta(days=i)).weekday() < 5 for i in range((end - start).days + 1))


def year_filter(year: int):
    return LeaveRequest.start_date.between(date(year, 1, 1), date(year, 12, 31))


def lock_employee(db: Session, key: int) -> Employee:
    # Serialize all changes to one employee's allowance, including first-time overrides.
    employee = db.get(Employee, key, with_for_update=True, populate_existing=True)
    if not employee:
        raise HTTPException(404, "Employee not found.")
    return employee


def balances(db: Session, key: int, year: int) -> dict[LeaveType, Balance]:
    quotas = dict(db.execute(select(Entitlement.leave_type, Entitlement.days).where(
        Entitlement.employee_id == key, Entitlement.year == year
    )).all())
    totals = db.execute(select(
        LeaveRequest.leave_type, LeaveRequest.status, func.sum(LeaveRequest.days)
    ).where(
        LeaveRequest.employee_id == key, year_filter(year), LeaveRequest.status != State.rejected
    ).group_by(LeaveRequest.leave_type, LeaveRequest.status))
    used = {(kind, state): days for kind, state, days in totals}
    result = {}
    for kind, default in DEFAULTS.items():
        allowance = quotas.get(kind, default)
        approved = used.get((kind, State.approved), 0)
        pending = used.get((kind, State.pending), 0)
        result[kind] = Balance(leave_type=kind, entitlement=allowance, approved=approved,
                               pending=pending, available=allowance - approved - pending)
    return result


def set_quota(db: Session, key: int, year: int, kind: LeaveType, days: int):
    lock_employee(db, key)
    current = balances(db, key, year)[kind]
    if days < current.approved + current.pending:
        raise HTTPException(409, "Allowance cannot be below approved and pending days.")
    db.merge(Entitlement(employee_id=key, year=year, leave_type=kind, days=days))
    db.commit()


def check_eligibility(db: Session, key: int, data: LeavePeriod) -> tuple[int, Balance]:
    employee = lock_employee(db, key)
    if employee.employment_status != Status.active:
        raise HTTPException(403, "Only active employees can request leave.")
    if data.start_date < employee.date_joined:
        raise HTTPException(422, "Leave cannot start before your joining date.")
    days = workdays(data.start_date, data.end_date)
    if not days:
        raise HTTPException(422, "Include at least one weekday.")
    conflict = db.scalar(select(LeaveRequest.id).where(
        LeaveRequest.employee_id == key, LeaveRequest.status != State.rejected,
        LeaveRequest.start_date <= data.end_date, LeaveRequest.end_date >= data.start_date,
    ).limit(1))
    if conflict:
        raise HTTPException(409, "Dates overlap an approved or pending request.")
    balance = balances(db, key, data.start_date.year)[data.leave_type]
    if days > balance.available:
        raise HTTPException(409, f"Only {balance.available} days available.")
    return days, balance


def submit(db: Session, key: int, data: Application) -> LeaveRequest:
    # Callers commit the request and any associated confirmation together.
    days, _ = check_eligibility(db, key, data)
    record = LeaveRequest(employee_id=key, days=days, **data.model_dump())
    db.add(record)
    db.flush()
    return record


def review(db: Session, key: int, data: Review, user: User) -> LeaveRequest:
    record = db.get(LeaveRequest, key, with_for_update=True)
    if not record:
        raise HTTPException(404, "Request not found.")
    if record.employee_id == user.employee_id:
        raise HTTPException(403, "You cannot review your own leave.")
    if record.status != State.pending:
        raise HTTPException(409, "Request already reviewed.")
    employee = lock_employee(db, record.employee_id)
    if data.status == "approved" and (
        employee.employment_status != Status.active or record.start_date < employee.date_joined
    ):
        raise HTTPException(409, "Check employment status and joining date before approval.")
    record.status = State(data.status)
    record.comment = data.comment or None
    record.reviewed_by = user.id
    record.reviewed_at = datetime.now(UTC)
    db.commit()
    return record
