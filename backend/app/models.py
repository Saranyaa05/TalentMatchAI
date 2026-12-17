from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


JSONType = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Job(Base):
    """Job opening and its structured, recruiter-reviewed requirements."""

    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    department: Mapped[str] = mapped_column(String(120), default="Engineering", nullable=False)
    seniority_level: Mapped[str] = mapped_column(String(80), default="Mid-Senior", nullable=False)
    employment_type: Mapped[str] = mapped_column(String(60), default="Full-time", nullable=False)
    location: Mapped[str] = mapped_column(String(160), default="Remote", nullable=False)
    raw_description: Mapped[str] = mapped_column(Text, nullable=False)
    structured_requirements: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    analysis_status: Mapped[str] = mapped_column(String(30), default="DRAFT", nullable=False)
    requirements_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    resumes: Mapped[List["Resume"]] = relationship("Resume", back_populates="job", cascade="all, delete-orphan")
    evaluations: Mapped[List["Evaluation"]] = relationship("Evaluation", back_populates="job", cascade="all, delete-orphan")


class Candidate(Base):
    """Candidate entity deduplicated across repeated resume uploads."""

    __tablename__ = "candidates"
    __table_args__ = (
        UniqueConstraint("dedup_key", name="uq_candidates_dedup_key"),
        UniqueConstraint("candidate_code", name="uq_candidates_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    candidate_code: Mapped[str] = mapped_column(String(20), nullable=False)
    full_name: Mapped[str] = mapped_column(String(180), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    availability: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    dedup_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    resumes: Mapped[List["Resume"]] = relationship("Resume", back_populates="candidate", cascade="all, delete-orphan")
    evaluations: Mapped[List["Evaluation"]] = relationship("Evaluation", back_populates="candidate", cascade="all, delete-orphan")


class Resume(Base):
    """Uploaded or pasted resume document and its structured extracted profile."""

    __tablename__ = "resumes"
    __table_args__ = (
        Index("ix_resumes_content_hash", "content_hash"),
        Index("ix_resumes_job_id", "job_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    candidate_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("candidates.id", ondelete="SET NULL"), nullable=True)
    job_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=True)
    file_name: Mapped[str] = mapped_column(String(260), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    raw_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extracted_profile: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    parse_status: Mapped[str] = mapped_column(String(30), default="READY", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    profile_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    candidate: Mapped[Optional["Candidate"]] = relationship("Candidate", back_populates="resumes")
    job: Mapped[Optional["Job"]] = relationship("Job", back_populates="resumes")
    evaluations: Mapped[List["Evaluation"]] = relationship("Evaluation", back_populates="resume", cascade="all, delete-orphan")


class Evaluation(Base):
    """Explainable candidate-to-job match evaluation and deterministic score breakdown."""

    __tablename__ = "evaluations"
    __table_args__ = (
        Index("ix_evaluations_job_score", "job_id", "overall_score"),
        UniqueConstraint("job_id", "resume_id", name="uq_evaluations_job_resume"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    candidate_id: Mapped[str] = mapped_column(String(36), ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False)
    resume_id: Mapped[str] = mapped_column(String(36), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)

    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_score: Mapped[int] = mapped_column(Integer, nullable=False)
    recommendation: Mapped[str] = mapped_column(String(40), nullable=False)
    recommendation_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Complete", nullable=False)

    dimension_scores: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    strengths: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    skill_gaps: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    uncertainties: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    matched_skills: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    partial_skills: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    missing_skills: Mapped[List[str]] = mapped_column(JSONType, default=list, nullable=False)
    relevant_experience_summary: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    project_evidence_summary: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)

    ai_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recruiter_override_decision: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    recruiter_decision_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    ai_provider_used: Mapped[str] = mapped_column(String(80), nullable=False)
    ai_model_used: Mapped[str] = mapped_column(String(120), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    job: Mapped["Job"] = relationship("Job", back_populates="evaluations")
    candidate: Mapped["Candidate"] = relationship("Candidate", back_populates="evaluations")
    resume: Mapped["Resume"] = relationship("Resume", back_populates="evaluations")
    evidences: Mapped[List["EvaluationEvidence"]] = relationship(
        "EvaluationEvidence", back_populates="evaluation", cascade="all, delete-orphan"
    )
    interview_questions: Mapped[List["InterviewQuestion"]] = relationship(
        "InterviewQuestion", back_populates="evaluation", cascade="all, delete-orphan"
    )
    interview_notes: Mapped[List["InterviewNote"]] = relationship(
        "InterviewNote", back_populates="evaluation", cascade="all, delete-orphan"
    )


class EvaluationEvidence(Base):
    """Per-requirement evidence mapping linking job requirement to resume excerpts."""

    __tablename__ = "evaluation_evidences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    evaluation_id: Mapped[str] = mapped_column(String(36), ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False, index=True)
    requirement_text: Mapped[str] = mapped_column(String(400), nullable=False)
    requirement_category: Mapped[str] = mapped_column(String(50), nullable=False)
    classification: Mapped[str] = mapped_column(String(30), nullable=False)  # Direct | Partial | Missing | Unclear
    resume_evidence_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    match_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)  # High | Medium | Low
    distinction_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_explicit_in_resume: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    evaluation: Mapped["Evaluation"] = relationship("Evaluation", back_populates="evidences")


class InterviewQuestion(Base):
    """Targeted interview questions grounded in resume claims, gaps, and uncertainties."""

    __tablename__ = "interview_questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    evaluation_id: Mapped[str] = mapped_column(String(36), ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # TECHNICAL | PROJECT VERIFICATION | MISSING SKILL | UNCLEAR CLAIM
    question: Mapped[str] = mapped_column(Text, nullable=False)
    reason_for_asking: Mapped[str] = mapped_column(Text, nullable=False)
    strong_answer_indicators: Mapped[str] = mapped_column(Text, nullable=False)
    related_requirement: Mapped[str] = mapped_column(String(300), nullable=False)
    is_starred: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    evaluation: Mapped["Evaluation"] = relationship("Evaluation", back_populates="interview_questions")


class InterviewNote(Base):
    """Recruiter interview notes and handoff observations per candidate evaluation."""

    __tablename__ = "interview_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    evaluation_id: Mapped[str] = mapped_column(String(36), ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False, index=True)
    author_name: Mapped[str] = mapped_column(String(120), default="Recruiter", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    evaluation: Mapped["Evaluation"] = relationship("Evaluation", back_populates="interview_notes")


class ActivityLog(Base):
    """Audit trail of workspace actions displayed on the Dashboard."""

    __tablename__ = "activity_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(300), nullable=False)
    entity_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
