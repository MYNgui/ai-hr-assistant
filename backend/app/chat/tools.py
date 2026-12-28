"""Server-rendered employee results stay out of model history."""
import re
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from ..accounts import Role
from ..leave import service
from ..leave.schemas import Application, LeavePeriod
from .calls import TOOLS, BalanceArgs, ProfileArgs, today
from .schemas import Decision, LeaveDraft, ToolResult

CHINESE = {"annual": "年假", "medical": "病假", "advanced": "预支假"}


def review(db, key, result, data, checked=None):
    days, balance = checked or service.check_eligibility(db, key, data)
    result.draft = LeaveDraft(**data.model_dump())
    result.days = days
    result.available = balance.available
    result.token = uuid4()
    result.expires_at = datetime.now(UTC) + timedelta(minutes=15)
    result.state = "ready"


def execute(db, user, call, message):
    if call.name not in TOOLS:
        raise ValueError("Unsupported call")
    args = TOOLS[call.name][0].model_validate_json(call.arguments)
    result = ToolResult(name=call.name)
    zh = re.search(r"[\u4e00-\u9fff]", message)
    if user.role != Role.employee or user.employee_id is None:
        return ("仅关联员工档案的 Employee 账号可使用本人查询和申请功能。" if zh else
                "Self-service tools require a linked Employee account."), result
    key = user.employee_id
    if isinstance(args, ProfileArgs):
        e = user.employee
        return (f"{e.full_name} · {e.employee_id}\n{e.department} · {e.job_position}\n"
                f"{e.email}\n{e.phone_number or '—'}\n"
                f"{'入职日期' if zh else 'Joined'} {e.date_joined} · {e.employment_status.value}"), result

    year = args.year or today().year
    if isinstance(args, BalanceArgs):
        rows = service.balances(db, key, year).values()
        lines = [f"{year} 年个人假期余额" if zh else f"Your leave balances for {year}"]
        for b in rows:
            lines.append(
                f"{CHINESE[b.leave_type]}可用 {b.available} 天（总额 {b.entitlement}，已批 {b.approved}，待批 {b.pending}）"
                if zh else f"{b.leave_type.title()} leave · {b.available} days available "
                f"({b.entitlement} total, {b.approved} approved, {b.pending} pending)"
            )
        return "\n".join(lines), result

    draft = LeaveDraft(**args.model_dump(exclude={"days", "year"}))
    result.state = "draft"
    result.token = uuid4()
    result.employee_id = key
    result.draft = draft
    if draft.leave_type and draft.start_date and draft.end_date:
        try:
            period = LeavePeriod(**draft.model_dump(exclude={"reason"}))
            days, balance = service.check_eligibility(db, key, period)
        except ValidationError as exc:
            return exc.errors()[0]["msg"], result
        except HTTPException as exc:
            return exc.detail, result
        if args.days and args.days != days:
            return (f"日期包含 {days} 个工作日，请核对。" if zh else
                    f"These dates cover {days} working days. Check the requested duration."), result
        if draft.reason and call.name == "prepare_leave":
            review(db, key, result, draft, (days, balance))
            return ("已核对申请信息。请检查下方记录。" if zh else
                    "I checked the request details. Review the record below."), result
        return (f"日期符合条件，共 {days} 个工作日，可用 {balance.available} 天。" if zh else
                f"Eligible for {days} working day(s) with {balance.available} available."), result
    if args.days and draft.leave_type:
        year = draft.start_date.year if draft.start_date else year
        available = service.balances(db, key, year)[draft.leave_type].available
        enough = available >= args.days
        if zh:
            return (f"{year} 年{CHINESE[draft.leave_type]}可用 {available} 天，"
                    f"{'足够' if enough else '不足以'}申请 {args.days} 天。还需核对具体日期。"), result
        return (f"{year} · {available} {draft.leave_type} days available. "
                f"{'Enough' if enough else 'Not enough'} for {args.days} days. Dates still need checking."), result
    return ("请补全申请资料以检查资格。" if zh else
            "Complete the leave details to check eligibility."), result


def decide(db, user, turn, decision: Decision):
    result = ToolResult.model_validate(turn.tool) if turn.tool else None
    if (not result or result.employee_id != user.employee_id or result.token != decision.token
            or result.state not in ("draft", "ready")):
        raise HTTPException(409, "This action is no longer available. Reopen the conversation.")
    if decision.action == "review":
        if not decision.application:
            raise HTTPException(422, "Enter all leave details.")
        review(db, user.employee_id, result, decision.application)
    else:
        if decision.application is not None:
            raise HTTPException(422, "Changes require a new review.")
        if decision.action == "cancel":
            result.state = "cancelled"
        else:
            if result.state != "ready" or result.expires_at <= datetime.now(UTC):
                raise HTTPException(409, "Review your details again before confirming.")
            data = Application(**result.draft.model_dump())
            record = service.submit(db, user.employee_id, data)
            result.state = "submitted"
            result.request_id = record.id
        result.token = None
        result.expires_at = None
    turn.tool = result.model_dump(mode="json")
    db.commit()
    return result
