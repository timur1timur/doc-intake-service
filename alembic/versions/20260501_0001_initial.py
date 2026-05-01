"""initial

Revision ID: 20260501_0001
Revises: 
Create Date: 2026-05-01
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260501_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        document_status = postgresql.ENUM(
            "published",
            "draft",
            "archived",
            "unknown",
            name="document_status",
        )
        document_status.create(bind, checkfirst=True)

    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(length=1000), nullable=False),
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="queued"),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("records_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("errors_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicates_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("keywords_extracted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("log_path", sa.String(length=1000), nullable=True),
        sa.Column("files_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("files_fanned_out", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("raw_records_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("raw_records_done", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("idempotency_key", name="uq_ingestion_runs_idempotency_key"),
    )
    op.create_index("ix_ingestion_runs_idempotency_key", "ingestion_runs", ["idempotency_key"])

    op.create_table(
        "ingestion_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("ingestion_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=False, server_default="info"),
        sa.Column("message", sa.Text(), nullable=False),
    )
    op.create_index("ix_ingestion_logs_run_created_at", "ingestion_logs", ["run_id", "created_at"])
    op.create_index("ix_ingestion_logs_run_id", "ingestion_logs", ["run_id"])
    op.create_index("ix_ingestion_logs_created_at", "ingestion_logs", ["created_at"])
    op.create_index("ix_ingestion_logs_level", "ingestion_logs", ["level"])

    op.create_table(
        "raw_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("ingestion_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_file", sa.String(length=1000), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("raw_json", sa.Text(), nullable=False),
        sa.Column("inserted_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("run_id", "source_file", "line_number", name="uq_raw_documents_run_file_line"),
    )
    op.create_index("ix_raw_documents_run_id", "raw_documents", ["run_id"])
    op.create_index("ix_raw_documents_source_file", "raw_documents", ["source_file"])
    op.create_index("ix_raw_documents_inserted_at", "raw_documents", ["inserted_at"])
    op.create_index("ix_raw_documents_run_inserted_at", "raw_documents", ["run_id", "inserted_at"])

    op.create_table(
        "ingestion_errors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("ingestion_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("raw_document_id", sa.Integer(), sa.ForeignKey("raw_documents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_file", sa.String(length=1000), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("raw_record", sa.Text(), nullable=True),
    )
    op.create_index("ix_ingestion_errors_run_id", "ingestion_errors", ["run_id"])
    op.create_index("ix_ingestion_errors_raw_document_id", "ingestion_errors", ["raw_document_id"])

    op.create_table(
        "stg_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("raw_document_id", sa.Integer(), sa.ForeignKey("raw_documents.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("ingestion_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("is_valid", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("external_id", sa.String(length=255), nullable=True),
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("record_json", postgresql.JSONB() if is_pg else sa.JSON(), nullable=True),
    )
    op.create_index("ix_stg_documents_raw_document_id", "stg_documents", ["raw_document_id"])
    op.create_index("ix_stg_documents_run_id", "stg_documents", ["run_id"])
    op.create_index("ix_stg_documents_created_at", "stg_documents", ["created_at"])
    op.create_index("ix_stg_documents_is_valid", "stg_documents", ["is_valid"])
    op.create_index("ix_stg_documents_run_valid", "stg_documents", ["run_id", "is_valid"])
    op.create_index("ix_stg_documents_external_id", "stg_documents", ["external_id"])

    op.create_table(
        "authors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.UniqueConstraint("name", name="uq_authors_name"),
    )
    op.create_index("ix_authors_name", "authors", ["name"])

    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.UniqueConstraint("name", name="uq_organizations_name"),
    )
    op.create_index("ix_organizations_name", "organizations", ["name"])

    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.UniqueConstraint("name", name="uq_tags_name"),
    )
    op.create_index("ix_tags_name", "tags", ["name"])

    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("external_id", sa.String(length=255), nullable=False),
        sa.Column("source_file", sa.String(length=500), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=True),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("abstract", sa.Text(), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column(
            "status",
            (
                postgresql.ENUM(
                    "published",
                    "draft",
                    "archived",
                    "unknown",
                    name="document_status",
                    create_type=False,
                )
                if is_pg
                else sa.String(length=50)
            ),
            nullable=False,
            server_default="unknown",
        ),
        sa.Column("language", sa.String(length=50), nullable=True),
        sa.Column("document_type", sa.String(length=100), nullable=True),
        sa.Column("region", sa.String(length=100), nullable=True),
        sa.Column("url", sa.String(length=1000), nullable=True),
        sa.Column("doi", sa.String(length=255), nullable=True),
        sa.Column("citation_count", sa.Integer(), nullable=True),
        sa.Column("relevance_score", sa.Float(), nullable=True),
        sa.Column("word_count", sa.Integer(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("version", sa.String(length=50), nullable=True),
        sa.Column("open_access", sa.Boolean(), nullable=True),
        sa.Column("peer_reviewed", sa.Boolean(), nullable=True),
        sa.Column("published_at", sa.Date(), nullable=True),
        sa.Column("updated_at", sa.Date(), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("duplicate_of_id", sa.Integer(), sa.ForeignKey("documents.id"), nullable=True),
        sa.Column("keywords", sa.Text(), nullable=True),
        sa.Column("quality_score", sa.Float(), nullable=False, server_default="0"),
        sa.UniqueConstraint("source_file", "external_id", name="uq_document_source_external"),
    )
    op.create_index("ix_documents_external_id", "documents", ["external_id"])
    op.create_index("ix_documents_source_file", "documents", ["source_file"])
    op.create_index("ix_documents_title", "documents", ["title"])
    op.create_index("ix_documents_status", "documents", ["status"])
    op.create_index("ix_documents_published_at", "documents", ["published_at"])
    op.create_index("ix_documents_content_hash", "documents", ["content_hash"])

    op.create_table(
        "document_authors",
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id"), primary_key=True),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("authors.id"), primary_key=True),
    )
    op.create_table(
        "document_organizations",
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id"), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), primary_key=True),
    )
    op.create_table(
        "document_tags",
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id"), primary_key=True),
        sa.Column("tag_id", sa.Integer(), sa.ForeignKey("tags.id"), primary_key=True),
    )


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    op.drop_table("document_tags")
    op.drop_table("document_organizations")
    op.drop_table("document_authors")
    op.drop_index("ix_documents_content_hash", table_name="documents")
    op.drop_index("ix_documents_published_at", table_name="documents")
    op.drop_index("ix_documents_status", table_name="documents")
    op.drop_index("ix_documents_title", table_name="documents")
    op.drop_index("ix_documents_source_file", table_name="documents")
    op.drop_index("ix_documents_external_id", table_name="documents")
    op.drop_table("documents")
    op.drop_index("ix_tags_name", table_name="tags")
    op.drop_table("tags")
    op.drop_index("ix_organizations_name", table_name="organizations")
    op.drop_table("organizations")
    op.drop_index("ix_authors_name", table_name="authors")
    op.drop_table("authors")
    op.drop_index("ix_stg_documents_external_id", table_name="stg_documents")
    op.drop_index("ix_stg_documents_run_valid", table_name="stg_documents")
    op.drop_index("ix_stg_documents_is_valid", table_name="stg_documents")
    op.drop_index("ix_stg_documents_created_at", table_name="stg_documents")
    op.drop_index("ix_stg_documents_run_id", table_name="stg_documents")
    op.drop_index("ix_stg_documents_raw_document_id", table_name="stg_documents")
    op.drop_table("stg_documents")
    op.drop_index("ix_ingestion_errors_raw_document_id", table_name="ingestion_errors")
    op.drop_index("ix_ingestion_errors_run_id", table_name="ingestion_errors")
    op.drop_table("ingestion_errors")
    op.drop_index("ix_raw_documents_run_inserted_at", table_name="raw_documents")
    op.drop_index("ix_raw_documents_inserted_at", table_name="raw_documents")
    op.drop_index("ix_raw_documents_source_file", table_name="raw_documents")
    op.drop_index("ix_raw_documents_run_id", table_name="raw_documents")
    op.drop_table("raw_documents")
    op.drop_index("ix_ingestion_logs_level", table_name="ingestion_logs")
    op.drop_index("ix_ingestion_logs_created_at", table_name="ingestion_logs")
    op.drop_index("ix_ingestion_logs_run_id", table_name="ingestion_logs")
    op.drop_index("ix_ingestion_logs_run_created_at", table_name="ingestion_logs")
    op.drop_table("ingestion_logs")
    op.drop_index("ix_ingestion_runs_idempotency_key", table_name="ingestion_runs")
    op.drop_table("ingestion_runs")

    if is_pg:
        sa.Enum(name="document_status").drop(bind, checkfirst=True)
