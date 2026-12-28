from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from ..accounts import Role, User
from ..auth import Current, Database, require_roles, write_guard
from ..models import Employee
from . import service
from .models import LeaveRequest, LeaveType
from .schemas import Application, Balance, Quota, RequestRead, Review

router = APIRouter(prefix="/api/leave", tags=["Leave"])
staff = require_roles(Role.admin, Role.hr)
Year = Annotated[int, Query(ge=1900, le=9998)]
EmployeeFilter = Annotated[int | None, Query(gt=0, le=2147483647)]
Key = Annotated[int, Path(gt=0, le=2147483647)]


def scope(user: User, key: int | None) -> int | None:
    if user.role == Role.employee:
        if key is not None and key != user.employee_id:
            raise HTTPException(403, "Access denied.")
        return user.employee_id
    return key


@router.get("/balances", response_model=list[Balance])
def balances(db: Database, user: Current, year: Year, employee_id: EmployeeFilter = None):
    key = scope(user, employee_id)
    if key is None:
        raise HTTPException(422, "Select an employee.")
    if not db.get(Employee, key):
        raise HTTPException(404, "Employee not found.")
    return list(service.balances(db, key, year).values())


@router.put("/entitlements/{employee_id}/{kind}", dependencies=[write_guard, staff], status_code=204)
def set_entitlement(db: Database, employee_id: Key, year: Year, kind: LeaveType, data: Quota):
    service.set_quota(db, employee_id, year, kind, data.days)


@router.get("/requests", response_model=list[RequestRead])
def history(db: Database, user: Current, year: Year, employee_id: EmployeeFilter = None):
    key = scope(user, employee_id)
    query = select(LeaveRequest).where(service.year_filter(year)).options(
        joinedload(LeaveRequest.employee), joinedload(LeaveRequest.reviewer)
    ).order_by(LeaveRequest.id.desc())
    if key is not None:
        query = query.where(LeaveRequest.employee_id == key)
    return db.scalars(query).all()


@router.post("/requests", status_code=201, response_model=RequestRead,
             dependencies=[write_guard, require_roles(Role.employee)])
def apply(db: Database, user: Current, data: Application):
    record = service.submit(db, user.employee_id, data)
    db.commit()
    return record


@router.post("/requests/{request_id}/review", dependencies=[write_guard, staff],
             response_model=RequestRead)
def review(db: Database, user: Current, request_id: Key, data: Review):
    return service.review(db, request_id, data, user)
