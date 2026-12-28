from datetime import datetime
from hashlib import sha256
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..accounts import Role
from ..auth import Current, Database, require_roles, write_guard
from .documents import MAX_BYTES, split_document
from .encoder import embed
from .models import Passage, Policy

router = APIRouter(prefix="/api/policies", tags=["Policies"])
edit = [write_guard, require_roles(Role.admin, Role.hr)]


class PolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    filename: str
    chunks: int
    created_at: datetime


@router.get("", response_model=list[PolicyRead])
def listing(user: Current, db: Database):
    return db.scalars(select(Policy).order_by(Policy.created_at.desc())).all()


@router.post("", dependencies=edit, response_model=PolicyRead, status_code=201)
def publish(file: UploadFile, db: Database):
    name = (file.filename or "").strip()
    if not 1 <= len(name) <= 160 or any(c in name for c in "/\\") or not name.isprintable():
        raise HTTPException(422, "Use a filename of up to 160 printable characters.")
    if not name.lower().endswith((".pdf", ".docx")):
        raise HTTPException(415, "Only PDF and DOCX are supported.")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Maximum file size is 5 MB.")
    digest = sha256(data).hexdigest()
    duplicate = HTTPException(409, "This document has already been published.")
    if db.scalar(select(Policy.id).filter_by(digest=digest)):
        raise duplicate
    db.commit()
    chunks = split_document(name, data)
    vectors = embed([text for _, text in chunks])
    policy = Policy(filename=name, digest=digest, original=data, chunks=len(chunks))
    try:
        db.add(policy)
        db.flush()
        db.add_all(Passage(policy_id=policy.id, number=n, page=page, text=text, embedding=vector)
                   for n, ((page, text), vector) in enumerate(zip(chunks, vectors, strict=True), 1))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if exc.orig.sqlstate == "23505":
            raise duplicate from exc
        raise
    return policy


def find(db, key):
    policy = db.get(Policy, key)
    if not policy:
        raise HTTPException(404, "Policy not found.")
    return policy


@router.get("/{key}")
def download(key: UUID, user: Current, db: Database):
    policy = find(db, key)
    return Response(policy.original, media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(policy.filename),
        "X-Content-Type-Options": "nosniff",
    })


@router.delete("/{key}", dependencies=edit, status_code=204)
def remove(key: UUID, db: Database):
    db.delete(find(db, key))
    db.commit()
