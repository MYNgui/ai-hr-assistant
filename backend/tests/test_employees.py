from uuid import uuid4

import pytest

url = "/api/employees"


def test_lifecycle(client, profile):
    assert client.get("/health").json() == {"status": "ok"}
    created = client.post(url, json=profile)
    assert created.status_code == 201
    employee = created.json()
    assert employee["employee_id"] == profile["employee_id"].upper()
    assert employee["full_name"] == "Avery Example"
    item = f"{url}/{employee['id']}"
    assert employee in client.get(url).json()
    assert client.get(item).json() == employee
    profile.update(department="Finance", employment_status="inactive")
    assert client.put(item, json=profile).status_code == 200
    assert client.get(item).json()["department"] == "Finance"
    assert client.delete(item).status_code == 204
    assert client.get(item).status_code == 404
    assert client.put(item, json=profile).status_code == 404
    assert client.delete(item).status_code == 404


def test_conflicts(client, profile):
    first = client.post(url, json=profile).json()
    other = dict(profile, employee_id=uuid4().hex, email=profile["email"].upper())
    assert client.post(url, json=other).status_code == 409
    other["email"] = f"{uuid4().hex}@example.com"
    second = client.post(url, json=other).json()
    other["employee_id"] = first["employee_id"].lower()
    item = f"{url}/{second['id']}"
    assert client.put(item, json=other).status_code == 409
    assert client.get(item).json() == second


@pytest.mark.parametrize("field,value", [
    ("full_name", "  "), ("email", "invalid"), ("employee_id", "foo bar"),
    ("date_joined", "2025-02-30"), ("employment_status", "unknown"),
    ("phone_number", "hello"), ("id", 7),
])
def test_invalid(client, profile, field, value):
    profile[field] = value
    assert client.post(url, json=profile).status_code == 422

