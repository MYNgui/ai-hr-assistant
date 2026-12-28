from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from sqlalchemy import select, update

from app.accounts import Role, User
from app.auth import COOKIE, SECRET
from app.models import Employee

login = "/api/auth/login"
me = "/api/auth/me"
logout = "/api/auth/logout"
directory = "/api/employees"


def test_private_by_default(browser, profile):
    assert browser.get("/health").status_code == 200
    assert browser.get(me).status_code == 401
    assert browser.get(directory).status_code == 401
    assert browser.get(directory + "/1").status_code == 401
    assert browser.post(directory, json=profile).status_code == 401
    assert browser.put(directory + "/1", json=profile).status_code == 401
    assert browser.delete(directory + "/1").status_code == 401


def test_login_and_revocation(browser, account, connection):
    credentials = account()
    stored = connection.scalar(select(User.password_hash).where(User.email == credentials["email"]))
    assert stored.startswith("$argon2id$")
    wrong = browser.post(login, json=dict(credentials, password=uuid4().hex))
    missing = browser.post(login, json=dict(credentials, email=f"{uuid4().hex}@example.com"))
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()
    result = browser.post(login, json=credentials)
    assert set(result.json()) == {"email", "role", "employee_id"}
    assert "httponly" in result.headers["set-cookie"].lower()
    assert "samesite=strict" in result.headers["set-cookie"].lower()
    assert browser.get(me).json() == result.json()
    token = browser.cookies[COOKIE]
    assert browser.post(logout).status_code == 204
    assert COOKIE not in browser.cookies
    browser.cookies.set(COOKIE, token)
    assert browser.get(me).status_code == 401
    assert browser.post(logout).status_code == 204


def test_token_validation(client):
    token = client.cookies[COOKIE]
    payload = jwt.decode(token, SECRET, algorithms=["HS256"])
    client.cookies.clear()
    client.cookies.set(COOKIE, token + "bad")
    assert client.get(me).status_code == 401
    payload["exp"] = datetime.now(UTC) - timedelta(minutes=1)
    client.cookies.set(COOKIE, jwt.encode(payload, SECRET, algorithm="HS256"))
    assert client.get(me).status_code == 401


def test_hr(browser, account, profile):
    assert browser.post(login, json=account(Role.hr)).status_code == 200
    assert browser.get(directory).status_code == 200
    result = browser.post(directory, json=profile)
    assert result.status_code == 201
    item = f"{directory}/{result.json()['id']}"
    assert browser.put(item, json=dict(profile, department="HR")).status_code == 200
    assert browser.delete(item).status_code == 403
    assert browser.get(item).json()["department"] == "HR"


def test_employee_scope(browser, account, profile, connection):
    credentials = account(Role.employee)
    key = browser.post(login, json=credentials).json()["employee_id"]
    own = f"{directory}/{key}"
    assert browser.get(own).json()["email"] == profile["email"]
    assert browser.get(f"{directory}/{key + 1}").status_code == 403
    assert browser.get(directory).status_code == 403
    assert browser.post(directory, json=profile).status_code == 403
    assert browser.put(own, json=profile).status_code == 403
    assert browser.delete(own).status_code == 403
    connection.execute(update(Employee).where(Employee.id == key).values(employment_status="inactive"))
    assert browser.get(own).status_code == 401
    assert browser.post(login, json=credentials).status_code == 401


def test_role_and_account_status_are_live(client, connection):
    email = client.get(me).json()["email"]
    change = update(User).where(User.email == email)
    connection.execute(change.values(role=Role.hr))
    assert client.delete(directory + "/1").status_code == 403
    connection.execute(change.values(is_active=False))
    assert client.get(me).status_code == 401


def test_cross_site_form_guard(client, profile):
    client.headers["X-HR-Request"] = "0"
    assert client.post(logout).status_code == 403
    del client.headers["X-HR-Request"]
    assert client.post(directory, json=profile).status_code == 422
    assert client.get(me).status_code == 200


def test_linked_profile_protection(browser, account, profile):
    credentials = account(Role.employee)
    key = browser.post(login, json=credentials).json()["employee_id"]
    employee_cookie = browser.cookies[COOKIE]
    assert browser.post(login, json=account()).status_code == 200
    path = f"{directory}/{key}"
    assert browser.delete(path).status_code == 409
    assert browser.put(path, json=dict(profile, employment_status="inactive")).status_code == 200
    assert browser.put(path, json=profile).status_code == 200
    browser.cookies.clear()
    browser.cookies.set(COOKIE, employee_cookie)
    assert browser.get(me).status_code == 401
    assert browser.post(login, json=credentials).status_code == 200

