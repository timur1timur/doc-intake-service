"""ingestion_uploads

Revision ID: 20260501_0002
Revises: 20260501_0001
Create Date: 2026-05-01
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260501_0002"
down_revision = "20260501_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ingestion_uploads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("filename", sa.String(length=500), nullable=True),
        sa.Column("content_type", sa.String(length=200), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.UniqueConstraint("sha256", name="uq_ingestion_uploads_sha256"),
    )
    op.create_index("ix_ingestion_uploads_sha256", "ingestion_uploads", ["sha256"])
    op.create_index("ix_ingestion_uploads_created_at", "ingestion_uploads", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_ingestion_uploads_created_at", table_name="ingestion_uploads")
    op.drop_index("ix_ingestion_uploads_sha256", table_name="ingestion_uploads")
    op.drop_table("ingestion_uploads")

