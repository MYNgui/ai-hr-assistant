"""Allowlisted, read-only assistant calls. Confirmation is never a model tool."""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from pydantic import Field

from ..leave.models import LeaveType
from ..leave.schemas import Input
from ..policies.search import LEAVE_TYPES, PERSONAL
from .schemas import LeaveDraft


class ProfileArgs(Input):
    pass


class BalanceArgs(Input):
    year: int | None = Field(ge=1900, le=9998, strict=True)


class LeaveArgs(LeaveDraft):
    days: int | None = Field(ge=1, le=366, strict=True)
    year: int | None = Field(ge=1900, le=9998, strict=True)


TOOLS = {
    "get_my_profile": (ProfileArgs, "Read only my own employee profile."),
    "get_leave_balance": (BalanceArgs, "Read my personal leave balances for a year."),
    "check_leave_eligibility": (LeaveArgs, "Check if my leave is possible without submitting."),
    "prepare_leave": (LeaveArgs, "Prepare my leave details for review. Cannot submit or approve."),
}


def definitions():
    result = []
    for name, (args, description) in TOOLS.items():
        schema = args.model_json_schema()
        schema["required"] = list(schema["properties"])
        for prop in schema["properties"].values():
            prop.pop("default", None)
            prop.pop("pattern", None)  # Local string validation remains authoritative.
        result.append(dict(type="function", name=name, description=description,
                           parameters=schema, strict=True))
    return result


@dataclass(frozen=True)
class Call:
    name: str
    arguments: str


def today():
    return datetime.now(timezone(timedelta(hours=8))).date()


def local_call(message: str) -> Call | None:
    """Offline intent matching. Ambiguous details stay empty for the employee to fill."""
    def matches(pattern):
        return re.search(pattern, message, re.I)

    if matches(r"draft.*email|write.*email|写.*邮件|政策|手册|policy|policies|how do I check|如何查看|when should|how (?:far|early|long)|提前多久|什么时候.*申请"):
        return None
    if matches(r"my (?:employee |staff )?(?:profile|information|details|id|department|job|email|phone|position)|when did I join|我的?(?:个人资料|员工资料|员工信息|部门|职位|工号|入职日期)"):
        return Call("get_my_profile", "{}")
    if matches(r"approve|reject|approval|status|审批|批准|拒绝|进度|状态|代替|on behalf|EMP-\d+"):
        return None
    year_match = matches(r"(?<!\d)(19\d{2}|20\d{2}|21\d{2})(?!\d)")
    year = int(year_match[1]) if year_match else None
    if matches(r"next year|明年"):
        year = today().year + 1
    if matches(PERSONAL + r"|leave balance|remaining .*leave|leave remaining|am I entitled|我的.*额度|我.*假.*多少天|假还剩|假剩余|假还有|我有多少天.*假"):
        return Call("get_leave_balance", BalanceArgs(year=year).model_dump_json())
    check = matches(r"can I|eligible|eligibility|enough|可以|能否|够不够|能请")
    if not matches(r"leave|vacation|sick days|请假|休假|年假|病假|预支假"):
        return None
    if not check and not matches(r"apply|request|submit|book|take|请假|申请|提交|我要|想休|想请|帮我请|我想要"):
        return None
    reason = matches(r"(?:reason\s*[:：]|原因\s*[:：]|事由\s*[:：])\s*(.+)$")
    details = message[:reason.start()] if reason else message
    dates = re.findall(r"(?<!\d)\d{4}-\d\d-\d\d(?!\d)", details)
    count = re.search(r"(\d+)\s*(?:working )?(?:days?|天)", details, re.I)
    kinds = [LeaveType(name.split()[0]) for name, pattern in LEAVE_TYPES.items()
             if re.search(pattern, details, re.I)]
    start = dates[0] if 0 < len(dates) <= 2 else None
    end = dates[-1] if len(dates) == 2 else None
    if start and not end and (not count or count[1] == "1") and not matches(r"\bfrom\b|从"):
        end = start
    args = LeaveArgs(leave_type=kinds[0] if len(kinds) == 1 else None,
                     start_date=start, end_date=end, year=year,
                     days=int(count[1]) if count else None, reason=reason[1] if reason else None)
    return Call("check_leave_eligibility" if check else "prepare_leave", args.model_dump_json())
