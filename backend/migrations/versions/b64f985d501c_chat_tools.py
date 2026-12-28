"""Persist tool results and single-use leave proposals."""
from alembic import op
import sqlalchemy as sa

revision = "b64f985d501c"
down_revision = "e03bf1ce591a"


def upgrade():
    op.add_column("chat_turns", sa.Column("tool", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("chat_turns", "tool")
