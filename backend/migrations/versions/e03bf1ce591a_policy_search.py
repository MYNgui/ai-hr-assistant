"""Published policies, local multilingual E5 passages and citation snapshots."""
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

revision = "e03bf1ce591a"
down_revision = "c2aebd47f168"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table("policies",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("filename", sa.String(160), nullable=False),
        sa.Column("digest", sa.String(64), unique=True, nullable=False),
        sa.Column("original", sa.LargeBinary(), nullable=False),
        sa.Column("chunks", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("policy_passages",
        sa.Column("policy_id", sa.Uuid(), sa.ForeignKey("policies.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("number", sa.Integer(), primary_key=True),
        sa.Column("page", sa.Integer()),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("embedding", Vector(384), nullable=False))
    op.add_column("chat_turns", sa.Column("sources", sa.JSON(), nullable=False, server_default="[]"))


def downgrade():
    op.drop_column("chat_turns", "sources")
    op.drop_table("policy_passages")
    op.drop_table("policies")
