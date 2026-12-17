from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


# ==============================================================================
# Structured AI Outputs (Validated Strictly Before Any Downstream Use)
# ==============================================================================

class StructuredJobRequirements(BaseModel):
    job_title: str = ""
    seniority_level: str = ""
    required_experience: str = ""
    required_years_min: float = Field(default=0.0, ge=0.0, le=40.0)
    must_have_skills: List[str] = Field(default_factory=list)
    nice_to_have_skills: List[str] = Field(default_factory=list)
    education_requirements: str = ""
    responsibilities: List[str] = Field(default_factory=list)
    domain_knowledge: List[str] = Field(default_factory=list)
    important_constraints: List[str] = Field(default_factory=list)
    completeness_warnings: List[str] = Field(default_factory=list)


class ExperienceEntry(BaseModel):
    role: str
    company: str
    duration: str
    highlights: List[str] = Field(default_factory=list)


class ProjectEntry(BaseModel):
    name: str
    summary: str
    technologies: List[str] = Field(default_factory=list)
    measurable_outcome: Optional[str] = None


class EducationEntry(BaseModel):
    degree: str
    institution: str
    year: Optional[str] = None


class ExtractedResumeProfile(BaseModel):
    full_name: str = "Candidate"
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    availability: Optional[str] = None
    summary: str = ""
    years_of_experience: float = Field(default=0.0, ge=0.0, le=60.0)
    professional_experience: List[ExperienceEntry] = Field(default_factory=list)
    technical_and_domain_skills: List[str] = Field(default_factory=list)
    projects: List[ProjectEntry] = Field(default_factory=list)
    education: List[EducationEntry] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    employment_timeline: List[str] = Field(default_factory=list)
    measurable_accomplishments: List[str] = Field(default_factory=list)
    extraction_warnings: List[str] = Field(default_factory=list)


EvidenceClassification = Literal["Direct", "Partial", "Missing", "Unclear"]
RequirementCategory = Literal[
    "must_have", "nice_to_have", "experience", "domain", "impact", "constraint"
]
ConfidenceLevel = Literal["High", "Medium", "Low"]


class EvidenceAssessmentItem(BaseModel):
    requirement_text: str
    requirement_category: RequirementCategory
    classification: EvidenceClassification
    resume_evidence_excerpt: str
    match_explanation: str
    confidence: ConfidenceLevel
    distinction_note: str = ""
    is_explicit_in_resume: bool = True
    is_keyword_only_without_context: bool = False


class MatchingAssessmentOutput(BaseModel):
    """Structured AI assessment (no final numeric score allowed from LLM)."""

    evidences: List[EvidenceAssessmentItem] = Field(default_factory=list)
    matched_skills: List[str] = Field(default_factory=list)
    partial_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    strengths: List[str] = Field(default_factory=list)
    skill_gaps: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    relevant_experience_summary: List[Dict[str, Any]] = Field(default_factory=list)
    project_evidence_summary: List[Dict[str, Any]] = Field(default_factory=list)
    domain_fit_assessment: Literal["Strong", "Moderate", "Weak", "Unclear"] = "Moderate"
    role_relevance_assessment: Literal["High", "Moderate", "Low", "Unclear"] = "Moderate"
    impact_assessment: Literal["Strong", "Moderate", "Weak", "Unclear"] = "Moderate"
    practical_constraints_assessment: Literal["Aligned", "MinorRisk", "Unclear", "Mismatch"] = "Aligned"
    ai_explanation: str = ""
    overall_evidence_confidence: int = Field(default=75, ge=0, le=100)


QuestionCategory = Literal[
    "TECHNICAL", "PROJECT VERIFICATION", "MISSING SKILL", "UNCLEAR CLAIM"
]


class GeneratedInterviewQuestion(BaseModel):
    category: QuestionCategory
    question: str
    reason_for_asking: str
    strong_answer_indicators: str
    related_requirement: str


class InterviewQuestionsOutput(BaseModel):
    questions: List[GeneratedInterviewQuestion] = Field(default_factory=list)


# ==============================================================================
# API Request / Response Schemas
# ==============================================================================

class JobCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    department: str = Field(default="Engineering", max_length=120)
    seniority_level: str = Field(default="Mid-Senior", max_length=80)
    employment_type: str = Field(default="Full-time", max_length=60)
    location: str = Field(default="Remote", max_length=160)
    raw_description: str = Field(..., min_length=30)

    @field_validator("raw_description")
    @classmethod
    def check_description_not_blank(cls, v: str) -> str:
        if len(v.strip()) < 30:
            raise ValueError("Job description must contain at least 30 non-whitespace characters.")
        return v.strip()


class JobUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    department: Optional[str] = Field(default=None, max_length=120)
    seniority_level: Optional[str] = Field(default=None, max_length=80)
    employment_type: Optional[str] = Field(default=None, max_length=60)
    location: Optional[str] = Field(default=None, max_length=160)
    raw_description: Optional[str] = None
    status: Optional[Literal["ACTIVE", "ARCHIVED", "CLOSED"]] = None
    structured_requirements: Optional[StructuredJobRequirements] = None
    requirements_reviewed: Optional[bool] = None


class JobResponse(BaseModel):
    id: str
    title: str
    department: str
    seniority_level: str
    employment_type: str
    location: str
    raw_description: str
    structured_requirements: Dict[str, Any]
    analysis_status: str
    requirements_reviewed: bool
    status: str
    is_demo: bool
    candidate_count: int = 0
    created_at: datetime
    updated_at: datetime


class ResumePasteCreate(BaseModel):
    job_id: Optional[str] = None
    candidate_label: Optional[str] = Field(default=None, max_length=160)
    raw_text: str = Field(..., min_length=40)


class ResumeProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=180)
    email: Optional[str] = Field(default=None, max_length=200)
    location: Optional[str] = Field(default=None, max_length=160)
    availability: Optional[str] = Field(default=None, max_length=120)
    extracted_profile: ExtractedResumeProfile
    profile_reviewed: bool = True


class ResumeResponse(BaseModel):
    id: str
    candidate_id: Optional[str]
    candidate_code: Optional[str] = None
    candidate_name: Optional[str] = None
    job_id: Optional[str]
    file_name: str
    file_type: str
    file_size_bytes: int
    page_count: Optional[int]
    parse_status: str
    error_message: Optional[str]
    extracted_profile: Dict[str, Any]
    profile_reviewed: bool
    raw_text_preview: str = ""
    is_demo: bool
    created_at: datetime


class EvaluateBatchRequest(BaseModel):
    job_id: str
    resume_ids: List[str] = Field(..., min_length=1)


class RecruiterOverrideRequest(BaseModel):
    decision: Literal["Shortlist", "Human Review", "Hold", "Reject"]
    notes: str = Field(default="", max_length=2000)


class InterviewNoteCreate(BaseModel):
    author_name: str = Field(default="Morgan Lee", max_length=120)
    content: str = Field(..., min_length=1, max_length=5000)


class QuestionStarToggle(BaseModel):
    is_starred: bool


class EvaluationEvidenceResponse(BaseModel):
    id: str
    requirement_text: str
    requirement_category: str
    classification: str
    resume_evidence_excerpt: str
    match_explanation: str
    confidence: str
    distinction_note: str
    is_explicit_in_resume: bool


class InterviewQuestionResponse(BaseModel):
    id: str
    category: str
    question: str
    reason_for_asking: str
    strong_answer_indicators: str
    related_requirement: str
    is_starred: bool


class InterviewNoteResponse(BaseModel):
    id: str
    author_name: str
    content: str
    created_at: datetime
    updated_at: datetime


class EvaluationSummaryResponse(BaseModel):
    id: str
    job_id: str
    job_title: str
    candidate_id: str
    candidate_code: str
    candidate_name: str
    resume_id: str
    overall_score: float
    confidence_score: int
    recommendation: str
    recruiter_override_decision: Optional[str]
    status: str
    dimension_scores: Dict[str, Any]
    skill_gaps: List[str]
    uncertainties: List[str]
    is_demo: bool
    created_at: datetime


class EvaluationDetailResponse(EvaluationSummaryResponse):
    recommendation_rationale: str
    strengths: List[str]
    matched_skills: List[str]
    partial_skills: List[str]
    missing_skills: List[str]
    relevant_experience_summary: List[Dict[str, Any]]
    project_evidence_summary: List[Dict[str, Any]]
    ai_explanation: str
    recruiter_decision_notes: Optional[str]
    ai_provider_used: str
    ai_model_used: str
    candidate_location: Optional[str] = None
    candidate_availability: Optional[str] = None
    extracted_profile: Dict[str, Any] = Field(default_factory=dict)
    evidences: List[EvaluationEvidenceResponse] = Field(default_factory=list)
    interview_questions: List[InterviewQuestionResponse] = Field(default_factory=list)
    interview_notes: List[InterviewNoteResponse] = Field(default_factory=list)
