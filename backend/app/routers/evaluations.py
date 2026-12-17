from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import (
    ActivityLog,
    Evaluation,
    EvaluationEvidence,
    InterviewNote,
    InterviewQuestion,
    Job,
    Resume,
)
from app.schemas import (
    EvaluateBatchRequest,
    EvaluationDetailResponse,
    EvaluationEvidenceResponse,
    EvaluationSummaryResponse,
    ExtractedResumeProfile,
    InterviewNoteCreate,
    InterviewNoteResponse,
    InterviewQuestionResponse,
    MatchingAssessmentOutput,
    QuestionStarToggle,
    RecruiterOverrideRequest,
    StructuredJobRequirements,
)
from app.services.ai_provider import (
    AIProviderError,
    InvalidAIResponseError,
    MissingAPIKeyError,
    get_ai_provider,
)
from app.services.scoring_engine import compute_explainable_score

router = APIRouter(prefix="/api/evaluations", tags=["Evaluations"])


def _serialize_summary(ev: Evaluation) -> EvaluationSummaryResponse:
    return EvaluationSummaryResponse(
        id=ev.id,
        job_id=ev.job_id,
        job_title=ev.job.title if ev.job else "Unknown Role",
        candidate_id=ev.candidate_id,
        candidate_code=ev.candidate.candidate_code if ev.candidate else "TM-0000",
        candidate_name=ev.candidate.full_name if ev.candidate else "Candidate",
        resume_id=ev.resume_id,
        overall_score=ev.overall_score,
        confidence_score=ev.confidence_score,
        recommendation=ev.recommendation,
        recruiter_override_decision=ev.recruiter_override_decision,
        status=ev.status,
        dimension_scores=ev.dimension_scores or {},
        skill_gaps=ev.skill_gaps or [],
        uncertainties=ev.uncertainties or [],
        is_demo=ev.is_demo,
        created_at=ev.created_at,
    )


def _serialize_detail(ev: Evaluation) -> EvaluationDetailResponse:
    summary = _serialize_summary(ev)
    return EvaluationDetailResponse(
        **summary.model_dump(),
        recommendation_rationale=ev.recommendation_rationale,
        strengths=ev.strengths or [],
        matched_skills=ev.matched_skills or [],
        partial_skills=ev.partial_skills or [],
        missing_skills=ev.missing_skills or [],
        relevant_experience_summary=ev.relevant_experience_summary or [],
        project_evidence_summary=ev.project_evidence_summary or [],
        ai_explanation=ev.ai_explanation,
        recruiter_decision_notes=ev.recruiter_decision_notes,
        ai_provider_used=ev.ai_provider_used,
        ai_model_used=ev.ai_model_used,
        candidate_location=ev.candidate.location if ev.candidate else None,
        candidate_availability=ev.candidate.availability if ev.candidate else None,
        extracted_profile=ev.resume.extracted_profile if ev.resume else {},
        evidences=[
            EvaluationEvidenceResponse(
                id=item.id,
                requirement_text=item.requirement_text,
                requirement_category=item.requirement_category,
                classification=item.classification,
                resume_evidence_excerpt=item.resume_evidence_excerpt,
                match_explanation=item.match_explanation,
                confidence=item.confidence,
                distinction_note=item.distinction_note,
                is_explicit_in_resume=item.is_explicit_in_resume,
            )
            for item in ev.evidences
        ],
        interview_questions=[
            InterviewQuestionResponse(
                id=q.id,
                category=q.category,
                question=q.question,
                reason_for_asking=q.reason_for_asking,
                strong_answer_indicators=q.strong_answer_indicators,
                related_requirement=q.related_requirement,
                is_starred=q.is_starred,
            )
            for q in ev.interview_questions
        ],
        interview_notes=[
            InterviewNoteResponse(
                id=n.id,
                author_name=n.author_name,
                content=n.content,
                created_at=n.created_at,
                updated_at=n.updated_at,
            )
            for n in sorted(ev.interview_notes, key=lambda x: x.created_at, reverse=True)
        ],
    )


@router.get("", response_model=List[EvaluationSummaryResponse])
def list_evaluations(
    job_id: Optional[str] = Query(default=None),
    recommendation: Optional[str] = Query(default=None),
    min_score: Optional[float] = Query(default=None),
    max_score: Optional[float] = Query(default=None),
    search: Optional[str] = Query(default=None),
    sort_by: str = Query(default="overall_score"),
    db: Session = Depends(get_db),
):
    q = db.query(Evaluation).options(
        joinedload(Evaluation.job),
        joinedload(Evaluation.candidate),
    )
    if job_id:
        q = q.filter(Evaluation.job_id == job_id)
    if recommendation:
        q = q.filter(
            (Evaluation.recruiter_override_decision == recommendation)
            | ((Evaluation.recruiter_override_decision.is_(None)) & (Evaluation.recommendation == recommendation))
        )
    if min_score is not None:
        q = q.filter(Evaluation.overall_score >= min_score)
    if max_score is not None:
        q = q.filter(Evaluation.overall_score <= max_score)

    if sort_by == "created_at":
        q = q.order_by(Evaluation.created_at.desc())
    else:
        q = q.order_by(Evaluation.overall_score.desc())

    items = q.all()
    if search:
        term = search.strip().lower()
        items = [
            ev
            for ev in items
            if term in (ev.candidate.full_name or "").lower()
            or term in (ev.candidate.candidate_code or "").lower()
            or term in (ev.job.title or "").lower()
        ]
    return [_serialize_summary(ev) for ev in items]


@router.get("/compare")
def compare_evaluations(
    evaluation_ids: str = Query(..., description="Comma-separated evaluation IDs"),
    db: Session = Depends(get_db),
):
    ids = [i.strip() for i in evaluation_ids.split(",") if i.strip()]
    if len(ids) < 2:
        raise HTTPException(status_code=400, detail="Select at least 2 evaluations to compare.")

    evals = (
        db.query(Evaluation)
        .options(joinedload(Evaluation.job), joinedload(Evaluation.candidate), joinedload(Evaluation.resume))
        .filter(Evaluation.id.in_(ids))
        .all()
    )
    if len(evals) < 2:
        raise HTTPException(status_code=404, detail="One or more evaluations were not found.")

    job_ids = {e.job_id for e in evals}
    if len(job_ids) > 1:
        raise HTTPException(status_code=400, detail="Please compare candidates evaluated against the same job.")

    evals.sort(key=lambda e: e.overall_score, reverse=True)
    job = evals[0].job

    return {
        "job_id": job.id,
        "job_title": job.title,
        "candidates": [_serialize_detail(e) for e in evals],
    }


@router.post("/run", response_model=List[EvaluationSummaryResponse])
def run_evaluations(payload: EvaluateBatchRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    provider = get_ai_provider(get_settings())

    # Auto-analyze JD if recruiter has not analyzed it yet
    if not job.structured_requirements:
        try:
            jd_res = provider.analyze_job_description(job.title, job.seniority_level, job.raw_description)
            job.structured_requirements = jd_res.data.model_dump()
            job.analysis_status = "ANALYSED"
            db.flush()
        except MissingAPIKeyError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except (InvalidAIResponseError, AIProviderError) as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    requirements = StructuredJobRequirements.model_validate(job.structured_requirements)
    created_evals: List[Evaluation] = []

    for resume_id in payload.resume_ids:
        resume = db.query(Resume).filter(Resume.id == resume_id).first()
        if not resume:
            raise HTTPException(status_code=404, detail=f"Resume '{resume_id}' not found.")
        if resume.parse_status == "FAILED" or not resume.raw_text:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot score unreadable or failed resume '{resume.file_name}': {resume.error_message}",
            )
        if not resume.candidate_id:
            raise HTTPException(
                status_code=400,
                detail=f"Resume '{resume.file_name}' has no extracted candidate profile.",
            )

        profile = ExtractedResumeProfile.model_validate(resume.extracted_profile)
        try:
            match_res = provider.evaluate_candidate(job.title, requirements, profile, resume.raw_text)
            assessment = MatchingAssessmentOutput.model_validate(match_res.data)
            score_res = compute_explainable_score(requirements, profile, assessment)
            q_res = provider.generate_interview_questions(job.title, requirements, profile, assessment)
        except MissingAPIKeyError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except (InvalidAIResponseError, AIProviderError) as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        existing = (
            db.query(Evaluation)
            .filter(Evaluation.job_id == job.id, Evaluation.resume_id == resume.id)
            .first()
        )
        if existing:
            ev = existing
            db.query(EvaluationEvidence).filter(EvaluationEvidence.evaluation_id == ev.id).delete()
            db.query(InterviewQuestion).filter(InterviewQuestion.evaluation_id == ev.id).delete()
        else:
            ev = Evaluation(
                job_id=job.id,
                candidate_id=resume.candidate_id,
                resume_id=resume.id,
                overall_score=score_res.overall_score,
                confidence_score=score_res.confidence_score,
                recommendation=score_res.recommendation,
                recommendation_rationale=score_res.recommendation_rationale,
                status=score_res.status,
                ai_explanation=assessment.ai_explanation,
                ai_provider_used=match_res.provider_name,
                ai_model_used=match_res.model_name,
            )
            db.add(ev)
            db.flush()

        ev.overall_score = score_res.overall_score
        ev.confidence_score = score_res.confidence_score
        ev.recommendation = score_res.recommendation
        ev.recommendation_rationale = score_res.recommendation_rationale
        ev.status = score_res.status
        ev.dimension_scores = score_res.dimension_scores
        ev.strengths = assessment.strengths
        ev.skill_gaps = assessment.skill_gaps
        ev.uncertainties = assessment.uncertainties
        ev.matched_skills = assessment.matched_skills
        ev.partial_skills = assessment.partial_skills
        ev.missing_skills = assessment.missing_skills
        ev.relevant_experience_summary = assessment.relevant_experience_summary
        ev.project_evidence_summary = assessment.project_evidence_summary
        ev.ai_explanation = assessment.ai_explanation
        ev.ai_provider_used = match_res.provider_name
        ev.ai_model_used = match_res.model_name
        db.flush()

        for item in assessment.evidences:
            db.add(EvaluationEvidence(
                evaluation_id=ev.id,
                requirement_text=item.requirement_text,
                requirement_category=item.requirement_category,
                classification=item.classification,
                resume_evidence_excerpt=item.resume_evidence_excerpt,
                match_explanation=item.match_explanation,
                confidence=item.confidence,
                distinction_note=item.distinction_note,
                is_explicit_in_resume=item.is_explicit_in_resume,
            ))

        for q in q_res.data.questions:
            db.add(InterviewQuestion(
                evaluation_id=ev.id,
                category=q.category,
                question=q.question,
                reason_for_asking=q.reason_for_asking,
                strong_answer_indicators=q.strong_answer_indicators,
                related_requirement=q.related_requirement,
            ))

        db.add(ActivityLog(
            event_type="evaluation_completed",
            title=f"Evaluation completed · {score_res.recommendation}",
            subtitle=f"{resume.candidate.full_name if resume.candidate else 'Candidate'} · {job.title} ({score_res.overall_score:.0f}/100)",
            entity_type="evaluation",
            entity_id=ev.id,
        ))
        created_evals.append(ev)

    db.commit()
    for ev in created_evals:
        db.refresh(ev)
    return [_serialize_summary(ev) for ev in created_evals]


@router.get("/{evaluation_id}", response_model=EvaluationDetailResponse)
def get_evaluation(evaluation_id: str, db: Session = Depends(get_db)):
    ev = (
        db.query(Evaluation)
        .options(
            joinedload(Evaluation.job),
            joinedload(Evaluation.candidate),
            joinedload(Evaluation.resume),
            joinedload(Evaluation.evidences),
            joinedload(Evaluation.interview_questions),
            joinedload(Evaluation.interview_notes),
        )
        .filter(Evaluation.id == evaluation_id)
        .first()
    )
    if not ev:
        raise HTTPException(status_code=404, detail="Evaluation not found.")
    return _serialize_detail(ev)


@router.patch("/{evaluation_id}/override", response_model=EvaluationDetailResponse)
def override_recommendation(
    evaluation_id: str, payload: RecruiterOverrideRequest, db: Session = Depends(get_db)
):
    ev = db.query(Evaluation).filter(Evaluation.id == evaluation_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evaluation not found.")
    ev.recruiter_override_decision = payload.decision
    ev.recruiter_decision_notes = payload.notes.strip() or None
    ev.status = "Complete"
    db.add(ActivityLog(
        event_type="recruiter_decision",
        title=f"Recruiter marked {payload.decision}",
        subtitle=f"{ev.candidate.full_name} · {ev.job.title}",
        entity_type="evaluation",
        entity_id=ev.id,
    ))
    db.commit()
    return get_evaluation(evaluation_id, db)


@router.post("/{evaluation_id}/questions/regenerate", response_model=List[InterviewQuestionResponse])
def regenerate_questions(evaluation_id: str, db: Session = Depends(get_db)):
    ev = (
        db.query(Evaluation)
        .options(joinedload(Evaluation.job), joinedload(Evaluation.resume), joinedload(Evaluation.evidences))
        .filter(Evaluation.id == evaluation_id)
        .first()
    )
    if not ev:
        raise HTTPException(status_code=404, detail="Evaluation not found.")

    provider = get_ai_provider(get_settings())
    req = StructuredJobRequirements.model_validate(ev.job.structured_requirements)
    prof = ExtractedResumeProfile.model_validate(ev.resume.extracted_profile)
    assessment = MatchingAssessmentOutput(
        matched_skills=ev.matched_skills or [],
        partial_skills=ev.partial_skills or [],
        missing_skills=ev.missing_skills or [],
        strengths=ev.strengths or [],
        skill_gaps=ev.skill_gaps or [],
        uncertainties=ev.uncertainties or [],
        ai_explanation=ev.ai_explanation,
        overall_evidence_confidence=ev.confidence_score,
    )
    q_res = provider.generate_interview_questions(ev.job.title, req, prof, assessment)
    db.query(InterviewQuestion).filter(InterviewQuestion.evaluation_id == ev.id).delete()
    new_qs: List[InterviewQuestion] = []
    for q in q_res.data.questions:
        row = InterviewQuestion(
            evaluation_id=ev.id,
            category=q.category,
            question=q.question,
            reason_for_asking=q.reason_for_asking,
            strong_answer_indicators=q.strong_answer_indicators,
            related_requirement=q.related_requirement,
        )
        db.add(row)
        new_qs.append(row)
    db.commit()
    for row in new_qs:
        db.refresh(row)
    return [
        InterviewQuestionResponse(
            id=q.id,
            category=q.category,
            question=q.question,
            reason_for_asking=q.reason_for_asking,
            strong_answer_indicators=q.strong_answer_indicators,
            related_requirement=q.related_requirement,
            is_starred=q.is_starred,
        )
        for q in new_qs
    ]


@router.patch("/questions/{question_id}/star", response_model=InterviewQuestionResponse)
def toggle_star_question(
    question_id: str, payload: QuestionStarToggle, db: Session = Depends(get_db)
):
    q = db.query(InterviewQuestion).filter(InterviewQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")
    q.is_starred = payload.is_starred
    db.commit()
    db.refresh(q)
    return InterviewQuestionResponse(
        id=q.id,
        category=q.category,
        question=q.question,
        reason_for_asking=q.reason_for_asking,
        strong_answer_indicators=q.strong_answer_indicators,
        related_requirement=q.related_requirement,
        is_starred=q.is_starred,
    )


@router.post("/{evaluation_id}/notes", response_model=InterviewNoteResponse)
def add_interview_note(
    evaluation_id: str, payload: InterviewNoteCreate, db: Session = Depends(get_db)
):
    ev = db.query(Evaluation).filter(Evaluation.id == evaluation_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Evaluation not found.")
    note = InterviewNote(
        evaluation_id=evaluation_id,
        author_name=payload.author_name.strip() or "Recruiter",
        content=payload.content.strip(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return InterviewNoteResponse(
        id=note.id,
        author_name=note.author_name,
        content=note.content,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )
