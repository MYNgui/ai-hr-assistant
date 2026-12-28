"""Load only explicitly supplied demo credentials. Existing accounts are preserved."""
import sys
from dotenv import dotenv_values

from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.orm import Session

from .accounts import Role, User
from .database import engine
from .models import Employee

if __name__ == "__main__":
    credentials = dotenv_values(stream=sys.stdin)
    with Session(engine) as db, db.begin():
        for role in Role:
            email = f"{role.value}@example.com"
            if db.scalar(select(User.id).where(User.email == email)):
                continue
            password = credentials[f"DEMO_{role.name.upper()}_PASSWORD"]
            if len(password) < 16:
                raise ValueError("Use setup.ps1 to generate demo passwords")
            link = None
            if role == Role.employee:
                link = db.scalars(select(Employee.id).where(
                    Employee.employee_id == "EMP-1001",
                    Employee.email == "liam.chen@example.com",
                )).one()
            db.add(User(email=email, password_hash=PasswordHasher().hash(password),
                        role=role, employee_id=link))

