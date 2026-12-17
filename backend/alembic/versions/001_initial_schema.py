"""initial schema

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-14 20:35:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("department", sa.String(length=120), nullable=False),
        sa.Column("seniority_level", sa.String(length=80), nullable=False),
        sa.Column("employment_type", sa.String(length=60), nullable=False),
        sa.Column("location", sa.String(length=160), nullable=False),
        sa.Column("raw_description", sa.Text(), nullable=False),
        sa.Column("structured_requirements", JSON_TYPE, nullable=False),
        sa.Column("analysis_status", sa.String(length=30), nullable=False),
        sa.Column("requirements_reviewed", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "candidates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("candidate_code", sa.String(length=20), nullable=False),
        sa.Column("full_name", sa.String(length=180), nullable=False),
        sa.Column("email", sa.String(length=200), nullable=True),
        sa.Column("phone", sa.String(length=60), nullable=True),
        sa.Column("location", sa.String(length=160), nullable=True),
        sa.Column("availability", sa.String(length=120), nullable=True),
        sa.Column("dedup_key", sa.String(length=255), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_code", name="uq_candidates_code"),
        sa.UniqueConstraint("dedup_key", name="uq_candidates_dedup_key"),
    )
    op.create_index("ix_candidates_dedup_key", "candidates", ["dedup_key"], unique=False)

    op.create_table(
        "resumes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("candidate_id", sa.String(length=36), nullable=True),
        sa.Column("job_id", sa.String(length=36), nullable=True),
        sa.Column("file_name", sa.String(length=260), nullable=False),
        sa.Column("file_type", sa.String(length=20), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("extracted_profile", JSON_TYPE, nullable=False),
        sa.Column("parse_status", sa.String(length=30), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("profile_reviewed", sa.Boolean(), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resumes_content_hash", "resumes", ["content_hash"], unique=False)
    op.create_index("ix_resumes_job_id", "resumes", ["job_id"], unique=False)

    op.create_table(
        "evaluations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("candidate_id", sa.String(length=36), nullable=False),
        sa.Column("resume_id", sa.String(length=36), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("confidence_score", sa.Integer(), nullable=False),
        sa.Column("recommendation", sa.String(length=40), nullable=False),
        sa.Column("recommendation_rationale", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("dimension_scores", JSON_TYPE, nullable=False),
        sa.Column("strengths", JSON_TYPE, nullable=False),
        sa.Column("skill_gaps", JSON_TYPE, nullable=False),
        sa.Column("uncertainties", JSON_TYPE, nullable=False),
        sa.Column("matched_skills", JSON_TYPE, nullable=False),
        sa.Column("partial_skills", JSON_TYPE, nullable=False),
        sa.Column("missing_skills", JSON_TYPE, nullable=False),
        sa.Column("relevant_experience_summary", JSON_TYPE, nullable=False),
        sa.Column("project_evidence_summary", JSON_TYPE, nullable=False),
        sa.Column("ai_explanation", sa.Text(), nullable=False),
        sa.Column("recruiter_override_decision", sa.String(length=40), nullable=True),
        sa.Column("recruiter_decision_notes", sa.Text(), nullable=True),
        sa.Column("ai_provider_used", sa.String(length=80), nullable=False),
        sa.Column("ai_model_used", sa.String(length=120), nullable=False),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "resume_id", name="uq_evaluations_job_resume"),
    )
    op.create_index("ix_evaluations_job_score", "evaluations", ["job_id", "overall_score"], unique=False)

    op.create_table(
        "evaluation_evidences",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("evaluation_id", sa.String(length=36), nullable=False),
        sa.Column("requirement_text", sa.String(length=400), nullable=False),
        sa.Column("requirement_category", sa.String(length=50), nullable=False),
        sa.Column("classification", sa.String(length=30), nullable=False),
        sa.Column("resume_evidence_excerpt", sa.Text(), nullable=False),
        sa.Column("match_explanation", sa.Text(), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column("distinction_note", sa.Text(), nullable=False),
        sa.Column("is_explicit_in_resume", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["evaluation_id"], ["evaluations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evaluation_evidences_evaluation_id", "evaluation_evidences", ["evaluation_id"], unique=False)

    op.create_table(
        "interview_questions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("evaluation_id", sa.String(length=36), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("reason_for_asking", sa.Text(), nullable=False),
        sa.Column("strong_answer_indicators", sa.Text(), nullable=False),
        sa.Column("related_requirement", sa.String(length=300), nullable=False),
        sa.Column("is_starred", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["evaluation_id"], ["evaluations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_interview_questions_evaluation_id", "interview_questions", ["evaluation_id"], unique=False)

    op.create_table(
        "interview_notes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("evaluation_id", sa.String(length=36), nullable=False),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["evaluation_id"], ["evaluations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_interview_notes_evaluation_id", "interview_notes", ["evaluation_id"], unique=False)

    op.create_table(
        "activity_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("subtitle", sa.String(length=300), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=True),
        sa.Column("entity_id", sa.String(length=36), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_activity_logs_created_at", "activity_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_activity_logs_created_at", table_name="activity_logs")
    op.drop_table("activity_logs")
    op.drop_index("ix_interview_notes_evaluation_id", table_name="interview_notes")
    op.drop_table("interview_notes")
    op.drop_index("ix_interview_questions_evaluation_id", table_name="interview_questions")
    op.drop_table("interview_questions")
    op.drop_index("ix_evaluation_evidences_evaluation_id", table_name="evaluation_evidences")
    op.drop_table("evaluation_evidences")
    op.drop_index("ix_evaluations_job_score", table_name="evaluations")
    op.drop_table("evaluations")
    op.drop_index("ix_resumes_job_id", table_name="resumes")
    op.drop_index("ix_resumes_content_hash", table_name="resumes")
    op.drop_table("resumes")
    op.drop_index("ix_candidates_dedup_key", table_name="candidates")
    op.drop_table("candidates")
    op.drop_table("jobs")
