from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from .auth import router as auth_router
from .chat.routes import router as chat_router
from .database import get_session
from .employees import router
from .leave.routes import router as leave_router
from .models import Employee
from .policies.routes import router as policies_router

app = FastAPI(title="AI HR Assistant", version="0.1.0")
app.include_router(auth_router)
app.include_router(router)
app.include_router(leave_router)
app.include_router(chat_router)
app.include_router(policies_router)


@app.middleware("http")
async def api_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(OperationalError)
async def unavailable(request: Request, error: OperationalError):
    return JSONResponse(status_code=503, content={"detail": "Database unavailable."})


@app.get("/health")
def health(db: Annotated[Session, Depends(get_session)]) -> dict[str, str]:
    db.execute(select(Employee.id).limit(1))
    return {"status": "ok"}


