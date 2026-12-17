from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Evaluation, Job
from app.services.pdf_reports import generate_candidate_report_pdf, generate_job_comparison_pdf

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/evaluation/{evaluation_id}/pdf")
def download_evaluation_pdf(evaluation_id: str, db: Session = Depends(get_db)):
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

    pdf_bytes = generate_candidate_report_pdf(ev)
    filename = f"TalentMatch_{ev.candidate.candidate_code}_Report.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/job/{job_id}/comparison-pdf")
def download_job_comparison_pdf(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    evals = (
        db.query(Evaluation)
        .options(joinedload(Evaluation.candidate))
        .filter(Evaluation.job_id == job_id)
        .order_by(Evaluation.overall_score.desc())
        .all()
    )
    if not evals:
        raise HTTPException(status_code=400, detail="No evaluated candidates found for this job.")

    pdf_bytes = generate_job_comparison_pdf(job, evals)
    safe_title = "".join(c if c.isalnum() else "_" for c in job.title)[:40]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="TalentMatch_{safe_title}_Comparison.pdf"'},
    )


@router.get("/job/{job_id}/export-csv")
def export_job_csv(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    evals = (
        db.query(Evaluation)
        .options(joinedload(Evaluation.candidate))
        .filter(Evaluation.job_id == job_id)
        .order_by(Evaluation.overall_score.desc())
        .all()
    )

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        "Candidate Code",
        "Candidate Name",
        "Overall Score",
        "Confidence %",
        "Recommendation",
        "Must-Have (/30)",
        "Experience (/25)",
        "Domain Fit (/15)",
        "Impact (/15)",
        "Nice-to-Have (/10)",
        "Constraints (/5)",
        "Key Gaps",
    ])
    for ev in evals:
        ds = ev.dimension_scores or {}
        writer.writerow([
            ev.candidate.candidate_code,
            ev.candidate.full_name,
            ev.overall_score,
            ev.confidence_score,
            ev.recruiter_override_decision or ev.recommendation,
            ds.get("must_have_skills", {}).get("score", 0),
            ds.get("relevant_experience", {}).get("score", 0),
            ds.get("domain_fit", {}).get("score", 0),
            ds.get("evidence_of_impact", {}).get("score", 0),
            ds.get("nice_to_have_skills", {}).get("score", 0),
            ds.get("stability_constraints", {}).get("score", 0),
            "; ".join(ev.skill_gaps or []),
        ])

    return Response(
        content=out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="TalentMatch_Candidate_Results.csv"'},
    )
