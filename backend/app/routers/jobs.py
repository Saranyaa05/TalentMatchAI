from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import ActivityLog, Evaluation, Job
from app.schemas import JobCreate, JobResponse, JobUpdate, StructuredJobRequirements
from app.services.ai_provider import (
    AIProviderError,
    InvalidAIResponseError,
    MissingAPIKeyError,
    get_ai_provider,
)
from app.services.document_parser import DocumentParseError, parse_uploaded_file

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


def _serialize_job(job: Job, candidate_count: int = 0) -> JobResponse:
    return JobResponse(
        id=job.id,
        title=job.title,
        department=job.department,
        seniority_level=job.seniority_level,
        employment_type=job.employment_type,
        location=job.location,
        raw_description=job.raw_description,
        structured_requirements=job.structured_requirements or {},
        analysis_status=job.analysis_status,
        requirements_reviewed=job.requirements_reviewed,
        status=job.status,
        is_demo=job.is_demo,
        candidate_count=candidate_count,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("", response_model=List[JobResponse])
def list_jobs(db: Session = Depends(get_db)):
    counts = dict(
        db.query(Evaluation.job_id, func.count(Evaluation.id))
        .group_by(Evaluation.job_id)
        .all()
    )
    jobs = db.query(Job).order_by(Job.created_at.desc()).all()
    return [_serialize_job(j, counts.get(j.id, 0)) for j in jobs]


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, db: Session = Depends(get_db)):
    job = Job(
        title=payload.title.strip(),
        department=payload.department.strip(),
        seniority_level=payload.seniority_level.strip(),
        employment_type=payload.employment_type.strip(),
        location=payload.location.strip(),
        raw_description=payload.raw_description,
        structured_requirements={},
        analysis_status="DRAFT",
        requirements_reviewed=False,
    )
    db.add(job)
    db.flush()
    db.add(ActivityLog(
        event_type="job_created",
        title="Job description created",
        subtitle=f"{job.title} · {job.department}",
        entity_type="job",
        entity_id=job.id,
    ))
    db.commit()
    db.refresh(job)
    return _serialize_job(job, 0)


@router.post("/upload-jd")
async def upload_jd_file(file: UploadFile = File(...)):
    """Extract raw text from an uploaded PDF or DOCX job description."""
    settings = get_settings()
    content = await file.read()
    try:
        parsed = parse_uploaded_file(file.filename or "job_description", content, settings.max_upload_bytes)
    except DocumentParseError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {
        "file_name": parsed.file_name,
        "file_type": parsed.file_type,
        "raw_text": parsed.raw_text,
    }


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    count = db.query(Evaluation).filter(Evaluation.job_id == job.id).count()
    return _serialize_job(job, count)


@router.put("/{job_id}", response_model=JobResponse)
def update_job(job_id: str, payload: JobUpdate, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    if payload.title is not None:
        job.title = payload.title.strip()
    if payload.department is not None:
        job.department = payload.department.strip()
    if payload.seniority_level is not None:
        job.seniority_level = payload.seniority_level.strip()
    if payload.employment_type is not None:
        job.employment_type = payload.employment_type.strip()
    if payload.location is not None:
        job.location = payload.location.strip()
    if payload.raw_description is not None:
        if len(payload.raw_description.strip()) < 30:
            raise HTTPException(status_code=400, detail="Job description must be at least 30 characters.")
        job.raw_description = payload.raw_description.strip()
    if payload.status is not None:
        job.status = payload.status
    if payload.structured_requirements is not None:
        job.structured_requirements = payload.structured_requirements.model_dump()
        job.analysis_status = "ANALYSED"
    if payload.requirements_reviewed is not None:
        job.requirements_reviewed = payload.requirements_reviewed

    db.add(ActivityLog(
        event_type="job_updated",
        title="Role requirements updated",
        subtitle=f"{job.title} · {'Reviewed' if job.requirements_reviewed else 'Draft'}",
        entity_type="job",
        entity_id=job.id,
    ))
    db.commit()
    db.refresh(job)
    count = db.query(Evaluation).filter(Evaluation.job_id == job.id).count()
    return _serialize_job(job, count)


@router.post("/{job_id}/analyze", response_model=JobResponse)
def analyze_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    try:
        provider = get_ai_provider(get_settings())
        ai_res = provider.analyze_job_description(job.title, job.seniority_level, job.raw_description)
        validated = StructuredJobRequirements.model_validate(ai_res.data)
    except MissingAPIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except InvalidAIResponseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    job.structured_requirements = validated.model_dump()
    job.analysis_status = "ANALYSED"
    job.requirements_reviewed = False
    db.add(ActivityLog(
        event_type="job_analysed",
        title="Job requirements analysed",
        subtitle=f"{job.title} · {len(validated.must_have_skills)} must-have skills extracted",
        entity_type="job",
        entity_id=job.id,
    ))
    db.commit()
    db.refresh(job)
    count = db.query(Evaluation).filter(Evaluation.job_id == job.id).count()
    return _serialize_job(job, count)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    db.delete(job)
    db.commit()
    return None
