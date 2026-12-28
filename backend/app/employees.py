from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .accounts import LoginSession, Role, User
from .auth import Current, Database, require_roles, write_guard
from .models import Employee, Status
from .schemas import EmployeeRead, EmployeeWrite

router = APIRouter(prefix="/api/employees", tags=["Employees"])
staff = require_roles(Role.admin, Role.hr)
EmployeeKey = Annotated[int, Path(gt=0, le=2147483647)]


def find_employee(db: Session, employee_key: int) -> Employee:
    employee = db.get(Employee, employee_key)
    if employee is None:
        raise HTTPException(404, "Employee not found.")
    return employee


def save(db: Session, employee: Employee) -> Employee:
    db.add(employee)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        conflicts = {
            "uq_employees_email": "Email already exists.",
            "uq_employees_employee_id": "Employee ID already exists.",
        }
        message = conflicts.get(error.orig.diag.constraint_name)
        if not message:
            raise
        raise HTTPException(409, message) from error
    return employee


@router.get("", dependencies=[staff], response_model=list[EmployeeRead])
def list_employees(db: Database):
    return db.scalars(select(Employee).order_by(Employee.id.desc())).all()


@router.post("", dependencies=[write_guard, staff], response_model=EmployeeRead, status_code=201)
def create_employee(data: EmployeeWrite, db: Database):
    return save(db, Employee(**data.model_dump()))


@router.get("/{employee_key}", response_model=EmployeeRead)
def read_employee(employee_key: EmployeeKey, db: Database, user: Current):
    if user.role == Role.employee and user.employee_id != employee_key:
        raise HTTPException(403, "Access denied.")
    return find_employee(db, employee_key)


@router.put("/{employee_key}", dependencies=[write_guard, staff], response_model=EmployeeRead)
def replace_employee(employee_key: EmployeeKey, data: EmployeeWrite, db: Database):
    employee = find_employee(db, employee_key)
    for key, value in data.model_dump().items():
        setattr(employee, key, value)
    if data.employment_status == Status.inactive:
        linked = select(User.id).where(User.employee_id == employee_key)
        with db.no_autoflush:
            db.execute(delete(LoginSession).where(LoginSession.user_id.in_(linked)))
    return save(db, employee)


@router.delete("/{employee_key}", dependencies=[write_guard, require_roles(Role.admin)], status_code=204)
def delete_employee(employee_key: EmployeeKey, db: Database):
    db.delete(find_employee(db, employee_key))
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name in {"fk_quota_employee", "fk_request_employee"}:
            raise HTTPException(409, "Leave records exist. Set employee to inactive instead.") from error
        if error.orig.diag.constraint_name == "fk_user_employee":
            raise HTTPException(409, "Linked account exists. Set the employee to inactive instead.") from error
        raise

