from datetime import date

import pytest
from pydantic import ValidationError

from app.chat.calls import TOOLS, definitions, local_call
from app.leave.schemas import LeavePeriod
from app.leave.service import workdays


@pytest.mark.parametrize("first,last,expected", [
    ("2028-02-29", "2028-02-29", 1),
    ("2027-01-02", "2027-01-03", 0),
    ("2027-01-01", "2027-01-08", 6),
    ("2027-01-01", "2027-12-31", 261),
])
def test_inclusive_weekdays(first, last, expected):
    assert workdays(date.fromisoformat(first), date.fromisoformat(last)) == expected


def test_period_boundaries():
    for end in ("2027-01-03", "2028-01-01"):
        with pytest.raises(ValidationError):
            LeavePeriod(leave_type="medical", start_date="2027-01-04", end_date=end)


def test_model_contract_excludes_writes_and_identity():
    assert set(TOOLS) == {"get_my_profile", "get_leave_balance", "check_leave_eligibility", "prepare_leave"}
    for function in definitions():
        schema = function["parameters"]
        assert function["strict"] and schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"])
        assert set(schema["properties"]) <= {"year", "leave_type", "days", "start_date", "end_date", "reason"}


@pytest.mark.parametrize("text", ["yes", "确认", "Approve my leave", "Reject EMP-1001's request"])
def test_plain_text_is_never_confirmation(text):
    assert local_call(text) is None
