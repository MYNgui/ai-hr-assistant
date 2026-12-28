import json
import os
from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from openai import APITimeoutError, RateLimitError
from pydantic import ValidationError
from sqlalchemy import func, select, update

from ..accounts import Role
from ..auth import Current, Database, require_roles, write_guard
from ..policies.search import lookup
from . import provider, tools
from .calls import Call
from .models import Conversation, Turn
from .schemas import Decision, Inbox, Prompt, Summary, ToolResult, TurnRead

router = APIRouter(prefix="/api/chat", tags=["Assistant"])


def configuration():
    mode, model = provider.settings()
    if mode not in {"demo", "openai"} or not model or len(model) > 128:
        raise HTTPException(503, "Check AI_PROVIDER and OPENAI_MODEL on the server.")
    return mode, model


def owned(db, user_id, mode, key):
    item = db.scalar(select(Conversation).where(
        Conversation.id == key, Conversation.user_id == user_id, Conversation.provider == mode
    ))
    if not item:
        raise HTTPException(404, "Conversation not found.")
    return item


@router.get("/conversations", response_model=Inbox)
def inbox(user: Current, db: Database):
    mode, model = configuration()
    items = db.scalars(select(Conversation).where(
        Conversation.user_id == user.id, Conversation.provider == mode
    ).order_by(Conversation.updated_at.desc())).all()
    return Inbox(self_service=user.role == Role.employee, provider=mode, model=model, conversations=items)


@router.get("/conversations/{key}", response_model=list[TurnRead])
def messages(key: UUID, user: Current, db: Database):
    owned(db, user.id, configuration()[0], key)
    return db.scalars(select(Turn).where(Turn.conversation_id == key).order_by(Turn.number)).all()


@router.delete("/conversations/{key}", dependencies=[write_guard], status_code=204)
def remove(key: UUID, user: Current, db: Database):
    db.delete(owned(db, user.id, configuration()[0], key))
    db.commit()


@router.post("/conversations/{key}/leave", response_model=ToolResult,
             dependencies=[write_guard, require_roles(Role.employee)])
def leave_action(key: UUID, data: Decision, db: Database, user: Current):
    # Lock the latest revision before consuming or rotating its single-use token.
    conversation = db.scalar(select(Conversation).where(
        Conversation.id == key, Conversation.user_id == user.id,
        Conversation.provider == configuration()[0]
    ).with_for_update())
    if not conversation:
        raise HTTPException(404, "Conversation not found.")
    turn = db.get(Turn, (key, conversation.revision))
    return tools.decide(db, user, turn, data)


def event(**values):
    return json.dumps(values, ensure_ascii=False) + "\n"


@router.post("/stream", dependencies=[write_guard], response_class=StreamingResponse,
             responses={200: {"content": {"application/x-ndjson": {}}}})
def chat(data: Prompt, user: Current, db: Database):
    mode, model = configuration()
    if mode != data.provider:
        raise HTTPException(409, "Assistant mode changed. Refresh before sending.")
    if mode == "openai" and not os.getenv("OPENAI_API_KEY", "").strip():
        raise HTTPException(503, "OpenAI is not configured. Check the server settings.")
    key = data.conversation_id
    owner = user.id
    conversation = owned(db, owner, mode, key) if key else None
    if data.revision != (conversation.revision if conversation else 0):
        raise HTTPException(409, "Conversation changed. Reopen it before sending.")
    sources = lookup(db, data.message)
    history = []
    if key:
        recent = db.scalars(select(Turn).where(
            Turn.conversation_id == key, Turn.number <= data.revision
        ).order_by(Turn.number.desc()).limit(6)).all()
        for turn in reversed(recent):
            if turn.sources or turn.tool:
                continue  # Never reuse previous policy extracts as current evidence.
            history.extend([{"role": "user", "content": turn.question},
                            {"role": "assistant", "content": turn.answer}])
    # Release the database connection during network I/O.
    db.commit()

    def stream():
        parts = []
        tool = None
        citations = sources
        try:
            for chunk in provider.generate(mode, model, history, data.message, sources):
                if isinstance(chunk, Call):
                    if parts:
                        raise ValueError("Mixed tool and message output")
                    chunk, result = tools.execute(db, user, chunk, data.message)
                    tool = result.model_dump(mode="json")
                    citations = []
                    db.commit()  # Release any eligibility locks before streaming.
                parts.append(chunk)
                yield event(delta=chunk)
            answer = "".join(parts)
            if not answer.strip():
                yield event(error="No text returned. Try a different question.")
                return
        except ValidationError:
            yield event(error="Invalid tool details. Use YYYY-MM-DD dates, 1–366 days and a reason up to 500 characters.")
            return
        except RateLimitError:
            yield event(error="OpenAI limit reached. Check quota or try again later.")
            return
        except APITimeoutError:
            yield event(error="The assistant timed out. Please retry.")
            return
        except Exception:
            yield event(error="Reply interrupted. Check provider settings and retry.")
            return

        try:
            if key:
                # Only append if the client still has the most recent turn.
                item = db.scalar(update(Conversation).where(
                    Conversation.id == key, Conversation.user_id == owner,
                    Conversation.provider == mode, Conversation.revision == data.revision
                ).values(revision=data.revision + 1, updated_at=func.now())
                    .returning(Conversation).execution_options(populate_existing=True))
                if not item:
                    db.rollback()
                    yield event(error="Conversation changed. Reopen it before sending.")
                    return
            else:
                item = Conversation(user_id=owner, title=" ".join(data.message.split())[:80],
                                    provider=mode, revision=1)
                db.add(item)
                db.flush()
            db.add(Turn(conversation_id=item.id, number=item.revision,
                        question=data.message, answer=answer, model=model, sources=citations, tool=tool))
            summary = Summary.model_validate(item).model_dump(mode="json")
            db.commit()
        except Exception:
            db.rollback()
            yield event(error="Could not save the conversation. Reload history before retrying.")
            return
        yield event(done=summary, sources=citations, tool=tool)

    return StreamingResponse(stream(), media_type="application/x-ndjson",
                             headers={"X-Accel-Buffering": "no"})
