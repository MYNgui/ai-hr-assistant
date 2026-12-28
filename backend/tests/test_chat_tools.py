import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import update

from app.accounts import Role
from app.chat import provider
from app.chat.calls import Call
from app.chat.models import Turn
from app.leave.models import Entitlement

ROOT = "/api/chat/conversations"
HISTORY = "/api/leave/requests?year=2027"
APPLY = "Apply for annual leave from 2027-01-04 to 2027-01-06 reason: Trip"


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "demo")
    monkeypatch.setattr(provider, "sleep", lambda _: None)


@pytest.fixture
def employee(browser, account):
    login = browser.post("/api/auth/login", json=account(Role.employee))
    assert login.status_code == 200
    return browser


def send(client, message, **kwargs):
    response = client.post("/api/chat/stream", json={"message": message, **kwargs})
    assert response.status_code == 200, response.text
    events = [json.loads(line) for line in response.text.splitlines()]
    return events[-1], "".join(e.get("delta", "") for e in events)


def action(client, event, choice="confirm", **kwargs):
    path = ROOT + "/" + event["done"]["id"] + "/leave"
    return client.post(path, json={"action": choice, "token": event["tool"]["token"], **kwargs})


def test_self_service(employee, profile):
    result, text = send(employee, "Show my employee profile")
    assert result["tool"]["name"] == "get_my_profile"
    assert profile["employee_id"].upper() in text and profile["email"] in text
    result, text = send(employee, "我的年假余额 2027")
    assert "2027" in text and "14" in text and not result["sources"]
    result, text = send(employee, "Can I apply for 3 days of annual leave?")
    assert "Enough" in text and result["tool"]["state"] == "draft"
    assert action(employee, result).status_code == 409
    assert employee.get(HISTORY).json() == []


def test_review_then_confirm_once(employee):
    event, _ = send(employee, "Help me apply for leave.")
    application = dict(leave_type="annual", start_date="2027-01-08", end_date="2027-01-11", reason="Trip")
    checked = action(employee, event, "review", application=application)
    assert checked.status_code == 200, checked.text
    assert checked.json()["days"] == 2
    assert action(employee, event).status_code == 409
    event["tool"] = checked.json()
    assert action(employee, event, application=application).status_code == 422
    assert employee.get(HISTORY).json() == []
    saved = action(employee, event)
    assert saved.status_code == 200, saved.text
    assert saved.json()["state"] == "submitted"
    assert action(employee, event).status_code == 409
    rows = employee.get(HISTORY).json()
    assert len(rows) == 1 and rows[0]["status"] == "pending"
    assert rows[0]["id"] == saved.json()["request_id"]
    assert employee.get(ROOT + "/" + event["done"]["id"]).json()[0]["tool"] == saved.json()
    assert "12 days available" in send(employee, "My leave balance 2027")[1]
    conflict, text = send(employee, APPLY.replace("01-06", "01-08"))
    assert "overlap" in text and conflict["tool"]["state"] == "draft"


def test_recheck_quota_and_cancel(employee, connection):
    event, _ = send(employee, APPLY)
    assert event["tool"]["state"] == "ready"
    key = event["tool"]["employee_id"]
    connection.execute(Entitlement.__table__.insert().values(
        employee_id=key, year=2027, leave_type="annual", days=1))
    assert action(employee, event).status_code == 409
    assert action(employee, event, "cancel").json()["state"] == "cancelled"
    assert action(employee, event).status_code == 409
    assert employee.get(HISTORY).json() == []


def test_chinese_and_date_checks(employee):
    event, _ = send(employee, "帮我申请 2027-01-04 至 2027-01-05 的病假，原因：休息")
    tool = event["tool"]
    assert tool["state"] == "ready" and tool["days"] == 2
    assert tool["draft"]["reason"] == "休息" and tool["draft"]["leave_type"] == "medical"
    path = ROOT + "/" + event["done"]["id"] + "/leave"
    assert employee.post(path, headers={"X-HR-Request": "0"},
                         json={"token": tool["token"], "action": "confirm"}).status_code == 403
    assert action(employee, event, "cancel").status_code == 200
    for question in [
        "Apply for medical leave on 2027-01-03 reason: Test",
        "Apply for annual leave from 2026-12-30 to 2027-01-04 reason: Test",
        "Apply for advanced leave from 2027-01-04 to 2027-01-08 reason: Test",
    ]:
        event, _ = send(employee, question)
        assert event["tool"]["state"] == "draft"
        assert action(employee, event).status_code == 409
    assert employee.get(HISTORY).json() == []


def test_expired_and_superseded(employee, connection):
    event, _ = send(employee, APPLY)
    tool = dict(event["tool"], expires_at=(datetime.now(UTC) - timedelta(minutes=1)).isoformat())
    connection.execute(update(Turn).where(Turn.conversation_id == UUID(event["done"]["id"])).values(tool=tool))
    assert action(employee, event).status_code == 409
    other, _ = send(employee, APPLY)
    send(employee, "yes", conversation_id=other["done"]["id"], revision=1)
    assert action(employee, other).status_code == 409
    assert employee.get(HISTORY).json() == []


def test_account_and_role_boundary(employee, account, profile):
    event, _ = send(employee, APPLY)
    profile.update(employee_id=uuid4().hex, email=uuid4().hex + "@example.com")
    employee.post("/api/auth/login", json=account(Role.employee))
    assert action(employee, event).status_code == 404
    employee.post("/api/auth/login", json=account(Role.hr))
    assert action(employee, event).status_code == 403
    assert send(employee, APPLY)[0]["tool"]["token"] is None
    employee.cookies.clear()
    assert action(employee, event).status_code == 401


@pytest.mark.parametrize("call", [
    Call("approve_leave", "{}"), Call("submit_leave", "{}"),
    Call("get_my_profile", '{"employee_id": 1}'),
    Call("prepare_leave", '{"year":null,"days":null,"confirm":true}'),
])
def test_untrusted_calls_fail_closed(employee, monkeypatch, call):
    monkeypatch.setattr(provider, "generate", lambda *args: iter([call]))
    assert "error" in send(employee, "test")[0]
    assert employee.get(HISTORY).json() == []

