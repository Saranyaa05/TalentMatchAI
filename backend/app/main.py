from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import check_database_connection, get_db
from app.logging_utils import configure_logging
from app.models import ActivityLog, Evaluation, Job
from app.routers import evaluations, jobs, reports, resumes
from app.services.demo_seed import clear_demo_workspace, seed_demo_workspace

settings = get_settings()
logger = configure_logging(settings.LOG_LEVEL)

app = FastAPI(
    title="TalentMatch AI API",
    description="Explainable Resume-to-Job Matching and Recruitment Intelligence Platform",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs.router)
app.include_router(resumes.router)
app.include_router(evaluations.router)
app.include_router(reports.router)


@app.get("/api/health", tags=["System"])
def health_check():
    """Return database health and sanitized AI configuration status (never exposing secrets)."""
    db_status = check_database_connection()
    return {
        "status": "ok" if db_status["connected"] else "degraded",
        "app_name": settings.APP_NAME,
        "database": db_status,
        "ai": {
            "mode": settings.AI_MODE,
            "provider": settings.AI_PROVIDER if settings.AI_MODE == "live" else "mock",
            "model": settings.AI_MODEL if settings.AI_MODE == "live" else "deterministic-mock-v1",
            "endpoint_configured": bool(settings.AI_API_ENDPOINT.strip()),
            "api_key_configured": settings.has_api_key,
        },
    }


@app.get("/api/dashboard", tags=["Dashboard"])
def get_dashboard(db: Session = Depends(get_db)):
    """Compute real-time dashboard metrics, trend series, and recent records from the database."""
    total_jobs = db.query(Job).count()
    active_jobs_count = db.query(Job).filter(Job.status == "ACTIVE").count()

    evals = (
        db.query(Evaluation)
        .options(joinedload(Evaluation.job), joinedload(Evaluation.candidate))
        .order_by(Evaluation.created_at.desc())
        .all()
    )
    total_evaluated = len(evals)

    def effective_rec(ev: Evaluation) -> str:
        return ev.recruiter_override_decision or ev.recommendation

    shortlisted = sum(1 for e in evals if effective_rec(e) == "Shortlist")
    human_review = sum(1 for e in evals if effective_rec(e) == "Human Review")
    hold_count = sum(1 for e in evals if effective_rec(e) == "Hold")
    reject_count = sum(1 for e in evals if effective_rec(e) == "Reject")
    avg_score = round(sum(e.overall_score for e in evals) / total_evaluated, 1) if total_evaluated else 0.0

    # 30-day evaluation trend grouped by date
    today = datetime.now(timezone.utc).date()
    counts_by_day = defaultdict(int)
    for e in evals:
        dt = e.created_at.date() if e.created_at else today
        counts_by_day[dt] += 1

    trend = []
    for offset in range(13, -1, -1):
        d = today - timedelta(days=offset)
        trend.append({
            "date": d.strftime("%b %d"),
            "evaluations": counts_by_day.get(d, 0),
        })

    job_eval_counts = dict(
        db.query(Evaluation.job_id, func.count(Evaluation.id)).group_by(Evaluation.job_id).all()
    )
    recent_jobs = db.query(Job).filter(Job.status == "ACTIVE").order_by(Job.created_at.desc()).limit(5).all()
    recent_activity = db.query(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(8).all()

    return {
        "kpis": {
            "total_jobs": total_jobs,
            "active_jobs": active_jobs_count,
            "total_candidates_evaluated": total_evaluated,
            "shortlisted_candidates": shortlisted,
            "human_review_candidates": human_review,
            "hold_candidates": hold_count,
            "reject_candidates": reject_count,
            "average_match_score": avg_score,
        },
        "recommendation_distribution": [
            {"name": "Shortlist", "value": shortlisted},
            {"name": "Human Review", "value": human_review},
            {"name": "Hold", "value": hold_count},
            {"name": "Reject", "value": reject_count},
        ],
        "evaluation_trend": trend,
        "recent_activity": [
            {
                "id": a.id,
                "event_type": a.event_type,
                "title": a.title,
                "subtitle": a.subtitle,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "is_demo": a.is_demo,
                "created_at": a.created_at,
            }
            for a in recent_activity
        ],
        "active_job_openings": [
            {
                "id": j.id,
                "title": j.title,
                "department": j.department,
                "location": j.location,
                "employment_type": j.employment_type,
                "candidate_count": job_eval_counts.get(j.id, 0),
                "analysis_status": j.analysis_status,
                "is_demo": j.is_demo,
                "updated_at": j.updated_at,
            }
            for j in recent_jobs
        ],
        "recent_evaluations": [
            {
                "id": e.id,
                "candidate_name": e.candidate.full_name if e.candidate else "Candidate",
                "candidate_code": e.candidate.candidate_code if e.candidate else "TM-0000",
                "job_title": e.job.title if e.job else "Role",
                "overall_score": e.overall_score,
                "recommendation": effective_rec(e),
                "is_demo": e.is_demo,
                "created_at": e.created_at,
            }
            for e in evals[:6]
        ],
    }


@app.post("/api/demo/seed", tags=["Demo"])
def seed_demo(db: Session = Depends(get_db)):
    """Load optional clearly labelled demonstration jobs, resumes, and evaluations."""
    return seed_demo_workspace(db)


@app.delete("/api/demo/clear", tags=["Demo"])
def clear_demo(db: Session = Depends(get_db)):
    """Remove optional demonstration records while keeping real user records intact."""
    return clear_demo_workspace(db)


# Optional single-origin SPA serving when frontend/dist is built alongside backend
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found.")
        candidate_file = FRONTEND_DIST / full_path
        if full_path and candidate_file.is_file():
            return FileResponse(str(candidate_file))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
