import os
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, SecretStr
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .accounts import LoginSession, Role, User
from .database import get_session

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
Database = Annotated[Session, Depends(get_session)]
SECRET = os.environ["JWT_SECRET"]
if len(SECRET) < 32:
    raise RuntimeError("Generate JWT_SECRET with setup.ps1")
COOKIE = "hr_session"
SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
TTL = 1800
hasher = PasswordHasher()
dummy_hash = hasher.hash(uuid4().hex)


def write_header(x_hr_request: Annotated[str, Header(examples=["1"])]):
    # Browsers require a CORS preflight to send this custom header cross-origin.
    if x_hr_request != "1":
        raise HTTPException(403, "Set X-HR-Request to 1.")


write_guard = Depends(write_header)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: SecretStr


class Identity(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    email: str
    role: Role
    employee_id: int | None


def session_key(request: Request) -> tuple[UUID, int] | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    try:
        claims = jwt.decode(token, SECRET, algorithms=["HS256"],
                            options={"require": ["sub", "exp", "iat", "jti"]})
        return UUID(claims["jti"]), int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None


def current_user(request: Request, db: Database) -> User:
    key = session_key(request)
    if key:
        user = db.scalar(select(User).join(LoginSession).where(
            LoginSession.id == key[0], User.id == key[1],
            LoginSession.expires_at > datetime.now(UTC),
        ))
        if user and user.enabled:
            return user
    raise HTTPException(401, "Sign in to continue.")


Current = Annotated[User, Depends(current_user)]


def require_roles(*roles: Role):
    def check(user: Current):
        if user.role not in roles:
            raise HTTPException(403, "Access denied.")
    return Depends(check)


@router.post("/login", dependencies=[write_guard], response_model=Identity)
def login(credentials: Credentials, db: Database, response: Response):
    user = db.scalar(select(User).where(User.email == credentials.email.lower()))
    password = credentials.password.get_secret_value()
    try:
        valid = len(password) <= 256 and hasher.verify(
            user.password_hash if user else dummy_hash, password
        )
    except VerificationError:
        valid = False
    if not valid or not user or not user.enabled:
        raise HTTPException(401, "Invalid email or password.")

    now = datetime.now(UTC)
    expires = now + timedelta(seconds=TTL)
    sid = uuid4()
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    db.add(LoginSession(id=sid, user_id=user.id, expires_at=expires))
    db.commit()
    token = jwt.encode({"sub": str(user.id), "jti": str(sid), "iat": now,
                        "exp": expires}, SECRET, algorithm="HS256")
    response.set_cookie(COOKIE, token, max_age=TTL, path="/api",
                        secure=SECURE, httponly=True, samesite="strict")
    return user


@router.get("/me", response_model=Identity)
def me(user: Current):
    return user


@router.post("/logout", dependencies=[write_guard], status_code=204)
def logout(request: Request, response: Response, db: Database):
    key = session_key(request)
    if key:
        db.execute(delete(LoginSession).where(
            LoginSession.id == key[0], LoginSession.user_id == key[1]
        ))
        db.commit()
    response.delete_cookie(COOKIE, path="/api", secure=SECURE,
                           httponly=True, samesite="strict")

