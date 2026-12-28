from alembic import context

from app.database import engine
from app.accounts import User, LoginSession
from app.leave.models import Entitlement, LeaveRequest
from app.chat.models import Conversation, Turn
from app.models import Base
from app.policies.models import Policy, Passage

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()



