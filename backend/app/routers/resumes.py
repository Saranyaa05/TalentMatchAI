from __future__ import annotations

import secrets
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import ActivityLog, Candidate, Job, Resume
from app.schemas import ExtractedResumeProfile, ResumePasteCreate, ResumeProfileUpdate, ResumeResponse
from app.services.ai_provider import (
    AIProviderError,
    InvalidAIResponseError,
    MissingAPIKeyError,
    get_ai_provider,
)
from app.services.document_parser import (
    DocumentParseError,
    ParsedDocument,
    derive_dedup_key,
    parse_pasted_text,
    parse_uploaded_file,
)

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])


def _generate_candidate_code(db: Session) -> str:
    for _ in range(10):
        code = f"TM-{secrets.randbelow(9000) + 1000}"
        if not db.query(Candidate).filter(Candidate.candidate_code == code).first():
            return code
    return f"TM-{secrets.token_hex(3).upper()}"


def _serialize_resume(r: Resume) -> ResumeResponse:
    cand = r.candidate
    preview = (r.raw_text or "")[:360]
    return ResumeResponse(
        id=r.id,
        candidate_id=r.candidate_id,
        candidate_code=cand.candidate_code if cand else None,
        candidate_name=cand.full_name if cand else None,
        job_id=r.job_id,
        file_name=r.file_name,
        file_type=r.file_type,
        file_size_bytes=r.file_size_bytes,
        page_count=r.page_count,
        parse_status=r.parse_status,
        error_message=r.error_message,
        extracted_profile=r.extracted_profile or {},
        profile_reviewed=r.profile_reviewed,
        raw_text_preview=preview,
        is_demo=r.is_demo,
        created_at=r.created_at,
    )


def _upsert_candidate_and_resume(
    db: Session,
    job_id: Optional[str],
    parsed: ParsedDocument,
) -> Resume:
    provider = get_ai_provider(get_settings())
    extraction = provider.extract_resume_profile(parsed.raw_text)
    profile = extraction.data

    dedup_key = derive_dedup_key(parsed.raw_text, profile.email)
    candidate = db.query(Candidate).filter(Candidate.dedup_key == dedup_key).first()
    if candidate is None:
        candidate = Candidate(
            candidate_code=_generate_candidate_code(db),
            full_name=profile.full_name,
            email=profile.email,
            phone=profile.phone,
            location=profile.location,
            availability=profile.availability,
            dedup_key=dedup_key,
        )
        db.add(candidate)
        db.flush()
    else:
        # Update non-empty fields on existing candidate record instead of creating duplicates
        if profile.full_name and profile.full_name != "Candidate":
            candidate.full_name = profile.full_name
        if profile.location:
            candidate.location = profile.location
        if profile.availability:
            candidate.availability = profile.availability

    # Check if exact same resume hash already uploaded for this job
    existing_resume = (
        db.query(Resume)
        .filter(Resume.job_id == job_id, Resume.content_hash == parsed.content_hash)
        .first()
    )
    if existing_resume:
        existing_resume.file_name = parsed.file_name
        existing_resume.extracted_profile = profile.model_dump()
        existing_resume.parse_status = "EXTRACTED"
        existing_resume.error_message = None
        db.flush()
        return existing_resume

    resume = Resume(
        candidate_id=candidate.id,
        job_id=job_id,
        file_name=parsed.file_name,
        file_type=parsed.file_type,
        file_size_bytes=parsed.file_size_bytes,
        page_count=parsed.page_count,
        content_hash=parsed.content_hash,
        raw_text=parsed.raw_text,
        extracted_profile=profile.model_dump(),
        parse_status="EXTRACTED",
        error_message=None,
        profile_reviewed=False,
    )
    db.add(resume)
    db.flush()
    return resume


@router.get("", response_model=List[ResumeResponse])
def list_resumes(
    job_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Resume)
    if job_id:
        q = q.filter(Resume.job_id == job_id)
    resumes = q.order_by(Resume.created_at.desc()).all()
    return [_serialize_resume(r) for r in resumes]


@router.post("/upload", response_model=List[ResumeResponse], status_code=status.HTTP_201_CREATED)
async def upload_resumes(
    job_id: str = Form(...),
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Selected job not found.")

    settings = get_settings()
    results: List[Resume] = []
    success_count = 0

    for upload in files:
        content = await upload.read()
        fname = upload.filename or "unnamed_file"
        ext = Path(fname).suffix.lower().lstrip(".") or "unknown"
        try:
            parsed = parse_uploaded_file(fname, content, settings.max_upload_bytes)
            resume = _upsert_candidate_and_resume(db, job.id, parsed)
            results.append(resume)
            success_count += 1
        except DocumentParseError as exc:
            failed = Resume(
                candidate_id=None,
                job_id=job.id,
                file_name=fname,
                file_type=ext[:20],
                file_size_bytes=len(content),
                parse_status="FAILED",
                error_message=str(exc),
                extracted_profile={},
            )
            db.add(failed)
            db.flush()
            results.append(failed)
        except MissingAPIKeyError as exc:
            db.rollback()
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except (InvalidAIResponseError, AIProviderError) as exc:
            failed = Resume(
                candidate_id=None,
                job_id=job.id,
                file_name=fname,
                file_type=ext[:20],
                file_size_bytes=len(content),
                parse_status="FAILED",
                error_message=f"AI extraction failed: {exc}",
                extracted_profile={},
            )
            db.add(failed)
            db.flush()
            results.append(failed)

    if success_count > 0:
        db.add(ActivityLog(
            event_type="resumes_uploaded",
            title="New resumes uploaded",
            subtitle=f"{job.title} · {success_count} file(s) extracted",
            entity_type="job",
            entity_id=job.id,
        ))
    db.commit()
    for r in results:
        db.refresh(r)
    return [_serialize_resume(r) for r in results]


@router.post("/paste", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
def paste_resume(payload: ResumePasteCreate, db: Session = Depends(get_db)):
    if payload.job_id:
        job = db.query(Job).filter(Job.id == payload.job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Selected job not found.")

    try:
        parsed = parse_pasted_text(payload.raw_text, payload.candidate_label)
        resume = _upsert_candidate_and_resume(db, payload.job_id, parsed)
    except DocumentParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MissingAPIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (InvalidAIResponseError, AIProviderError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    db.add(ActivityLog(
        event_type="resume_pasted",
        title="Pasted resume extracted",
        subtitle=f"{resume.file_name}",
        entity_type="resume",
        entity_id=resume.id,
    ))
    db.commit()
    db.refresh(resume)
    return _serialize_resume(resume)


@router.put("/{resume_id}/profile", response_model=ResumeResponse)
def update_resume_profile(
    resume_id: str, payload: ResumeProfileUpdate, db: Session = Depends(get_db)
):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    if resume.parse_status == "FAILED":
        raise HTTPException(status_code=400, detail="Cannot review profile for a failed/unreadable resume.")

    validated = ExtractedResumeProfile.model_validate(payload.extracted_profile)
    resume.extracted_profile = validated.model_dump()
    resume.profile_reviewed = payload.profile_reviewed

    if resume.candidate:
        if payload.full_name:
            resume.candidate.full_name = payload.full_name.strip()
        if payload.email is not None:
            resume.candidate.email = payload.email.strip() or None
        if payload.location is not None:
            resume.candidate.location = payload.location.strip() or None
        if payload.availability is not None:
            resume.candidate.availability = payload.availability.strip() or None

    db.commit()
    db.refresh(resume)
    return _serialize_resume(resume)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: str, db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    db.delete(resume)
    db.commit()
    return None
