import pytest

from app.accounts import Role

ROOT = "/api/leave"
REQUESTS = ROOT + "/requests"
LOGIN = "/api/auth/login"
YEAR = "?year=2026"
BALANCES = ROOT + "/balances" + YEAR
DATA = dict(leave_type="annual", start_date="2026-06-05", end_date="2026-06-08",
            reason="Family visit")


@pytest.fixture
def person(browser, account):
    credentials = account(Role.employee)
    key = browser.post(LOGIN, json=credentials).json()["employee_id"]
    return key, credentials


def test_approval_and_quota(browser, person, account):
    key, credentials = person
    created = browser.post(REQUESTS, json=DATA)
    assert created.status_code == 201, created.text
    assert created.json()["days"] == 2
    review = f"{REQUESTS}/{created.json()['id']}/review"
    quota = f"{ROOT}/entitlements/{key}/annual{YEAR}"
    assert browser.get(BALANCES).json()[0]["pending"] == 2
    assert browser.post(review, json={"status": "approved"}).status_code == 403
    assert browser.put(quota, json={"days": 30}).status_code == 403
    assert browser.post(REQUESTS, json=dict(DATA, leave_type="medical")).status_code == 409

    hr = account(Role.hr)
    browser.post(LOGIN, json=hr)
    assert browser.put(quota, json={"days": 1}).status_code == 409
    assert browser.put(quota, json={"days": 2}).status_code == 204
    approved = browser.post(review, json={"status": "approved"})
    assert approved.json()["reviewer_email"] == hr["email"]
    assert approved.json()["reviewed_at"]
    assert browser.post(review, json={"status": "approved"}).status_code == 409
    assert browser.post(REQUESTS, json=DATA).status_code == 403

    browser.post(LOGIN, json=credentials)
    assert browser.get(BALANCES).json()[0] == dict(
        leave_type="annual", entitlement=2, approved=2, pending=0, available=0)
    assert browser.get(ROOT + "/balances?year=2027").json()[0]["available"] == 14
    assert browser.get(REQUESTS + YEAR).json()[0]["status"] == "approved"
    later = dict(DATA, start_date="2026-07-01", end_date="2026-07-01")
    assert browser.post(REQUESTS, json=later).status_code == 409
    assert browser.post(REQUESTS, json=dict(later, leave_type="medical")).status_code == 201


def test_rejection_release(browser, person, account):
    key, credentials = person
    data = dict(DATA, leave_type="advanced")
    item = browser.post(REQUESTS, json=data).json()
    assert browser.get(BALANCES).json()[2]["available"] == 1
    browser.post(LOGIN, json=account())
    path = f"{REQUESTS}/{item['id']}/review"
    assert browser.post(path, json=dict(status="rejected", comment=" ")).status_code == 422
    assert browser.post(path, json=dict(status="rejected", comment="Reschedule")).status_code == 200
    browser.post(LOGIN, json=credentials)
    assert browser.get(REQUESTS + YEAR).json()[0]["comment"] == "Reschedule"
    assert browser.get(BALANCES).json()[2]["available"] == 3
    assert browser.post(REQUESTS, json=data).status_code == 201


def test_isolation(browser, person):
    key, _ = person
    for path in (BALANCES, REQUESTS + YEAR):
        assert browser.get(path + f"&employee_id={key + 1}").status_code == 403
    assert browser.post(REQUESTS, json=dict(DATA, employee_id=key + 1)).status_code == 422
    assert browser.post(REQUESTS, json=dict(DATA, status="approved")).status_code == 422
    assert browser.post(REQUESTS, json=dict(DATA, leave_type="advanced", end_date="2026-06-15")).status_code == 409
    browser.cookies.clear()
    assert browser.get(BALANCES).status_code == 401
    assert browser.get(REQUESTS + YEAR).status_code == 401
    assert browser.post(REQUESTS, json=DATA).status_code == 401


@pytest.mark.parametrize("start,end", [
    ("2026-06-06", "2026-06-07"), ("2026-12-31", "2027-01-01"),
    ("2026-06-08", "2026-06-05"), ("2024-01-01", "2024-01-02"),
])
def test_dates(browser, person, start, end):
    assert browser.post(REQUESTS, json=dict(DATA, start_date=start, end_date=end)).status_code == 422
