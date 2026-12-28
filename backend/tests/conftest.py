from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.accounts import Role, User
from app.auth import hasher
from app.database import engine, get_session
from app.main import app
from app.models import Employee
from app.schemas import EmployeeWrite


@pytest.fixture
def profile():
    key = uuid4().hex
    return dict(employee_id=key, full_name=" Avery Example ", email=f"{key}@example.com",
                department="Design", job_position="Designer", date_joined="2025-01-15",
                phone_number=None, employment_status="active")


@pytest.fixture
def connection():
    with engine.connect() as conn, conn.begin() as transaction:
        try:
            yield conn
        finally:
            transaction.rollback()


@pytest.fixture
def browser(connection):
    def override():
        with Session(bind=connection, join_transaction_mode="create_savepoint",
                     expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_session] = override
    try:
        with TestClient(app, base_url="https://testserver",
                        headers={"X-HR-Request": "1"}) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def account(connection, profile):
    def create(role=Role.admin):
        with Session(connection, join_transaction_mode="create_savepoint") as db:
            credentials = {"email": f"{uuid4().hex}@example.com", "password": uuid4().hex}
            person = Employee(**EmployeeWrite(**profile).model_dump()) if role == Role.employee else None
            db.add(User(role=role, email=credentials["email"], employee=person,
                        password_hash=hasher.hash(credentials["password"])))
            db.commit()
            return credentials
    return create


@pytest.fixture
def client(browser, account):
    assert browser.post("/api/auth/login", json=account()).status_code == 200
    return browser
