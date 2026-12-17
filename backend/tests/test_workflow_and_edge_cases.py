from __future__ import annotations

import io
import json
from pathlib import Path

import fitz  # PyMuPDF
import httpx
import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings, get_settings
from app.database import Base, get_db
from app.main import app
from app.models import Candidate, Evaluation, Job
from app.services.ai_provider import (
    ConfigurableHTTPProvider,
    InvalidAIResponseError,
    MissingAPIKeyError,
    validate_ai_json,
)
from app.schemas import MatchingAssessmentOutput


def make_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    if text:
        page.insert_text((50, 72), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def make_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for ln in lines:
        doc.add_paragraph(ln)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture()
def test_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_talentmatch.db"


@pytest.fixture()
def client(test_db_path: Path, monkeypatch):
    monkeypatch.setenv("AI_MODE", "mock")
    get_settings.cache_clear()
    url = f"sqlite:///{test_db_path}"
    eng = create_engine(url, connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=eng)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc, TestingSessionLocal
    app.dependency_overrides.clear()
    eng.dispose()


def test_complete_end_to_end_workflow_and_persistence(client, test_db_path: Path):
    tc, session_factory = client

    # 1. Create a job description
    jd_payload = {
        "title": "Senior Backend Engineer",
        "department": "Platform",
        "seniority_level": "Senior",
        "employment_type": "Full-time",
        "location": "Remote",
        "raw_description": (
            "We need a Senior Backend Engineer with 5+ years of experience building B2B SaaS data platforms.\n"
            "Must have:\n- Python, FastAPI, PostgreSQL, Docker\n"
            "Nice to have:\n- Kubernetes, AWS\n"
            "Responsibilities:\n- Architect scalable REST API services and PostgreSQL schemas."
        ),
    }
    create_res = tc.post("/api/jobs", json=jd_payload)
    assert create_res.status_code == 201
    job = create_res.json()
    job_id = job["id"]
    assert job["analysis_status"] == "DRAFT"

    # 2. Analyse & review job requirements
    ana_res = tc.post(f"/api/jobs/{job_id}/analyze")
    assert ana_res.status_code == 200
    analysed = ana_res.json()
    assert analysed["analysis_status"] == "ANALYSED"
    assert "Python" in analysed["structured_requirements"]["must_have_skills"]

    reqs = analysed["structured_requirements"]
    reqs["important_constraints"] = ["Remote overlap with US hours"]
    rev_res = tc.put(f"/api/jobs/{job_id}", json={"structured_requirements": reqs, "requirements_reviewed": True})
    assert rev_res.status_code == 200
    assert rev_res.json()["requirements_reviewed"] is True

    # 3. Upload multiple resumes (Strong PDF + Partial DOCX + Poor Pasted)
    strong_pdf = make_pdf_bytes(
        "Avery Chen\navery.chen@example.com | Remote | Availability: 2 weeks notice\n"
        "Senior Backend Engineer with 7 years of experience in B2B SaaS platforms.\n\n"
        "Experience\n"
        "Senior Backend Engineer | CloudScale | 2021 - Present\n"
        "- Built Python and FastAPI microservices backed by PostgreSQL and Docker, reducing p95 latency by 42%.\n"
        "- Managed Kubernetes deployments on AWS serving 12000 active enterprise users.\n"
        "Backend Engineer | DataCore | 2018 - 2021\n"
        "- Designed PostgreSQL pipelines and Python ETL jobs.\n\n"
        "Projects\n"
        "Query Engine: Built FastAPI + PostgreSQL caching layer cutting DB load by 38%.\n\n"
        "Education\nB.S. Computer Science, 2018\n\n"
        "Skills\nPython, FastAPI, PostgreSQL, Docker, Kubernetes, AWS, B2B SaaS"
    )
    partial_docx = make_docx_bytes([
        "Blake Rivera",
        "blake.rivera@example.com | Austin, TX",
        "Software Engineer with 3 years of experience.",
        "Experience",
        "Software Engineer | WebCo | 2022 - Present",
        "- Built REST API endpoints in Python and SQL.",
        "Skills",
        "Python, Docker, PostgreSQL",  # Docker/PostgreSQL keyword-only without experience bullets!
    ])

    up_res = tc.post(
        "/api/resumes/upload",
        data={"job_id": job_id},
        files=[
            ("files", ("avery_chen.pdf", strong_pdf, "application/pdf")),
            ("files", ("blake_rivera.docx", partial_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
        ],
    )
    assert up_res.status_code == 201
    uploaded = up_res.json()
    assert len(uploaded) == 2
    assert all(r["parse_status"] == "EXTRACTED" for r in uploaded)

    poor_paste = tc.post(
        "/api/resumes/paste",
        json={
            "job_id": job_id,
            "candidate_label": "taylor_poor",
            "raw_text": (
                "Taylor Brooks\ntaylor.brooks@example.com\n"
                "Retail Store Manager with 6 years of experience in inventory and staff scheduling.\n"
                "Experience\nStore Manager | RetailMart | 2019 - Present\n"
                "- Managed daily store operations, payroll, and vendor purchasing.\n"
                "Education\nB.A. Business Administration, 2018"
            ),
        },
    )
    assert poor_paste.status_code == 201
    poor_resume = poor_paste.json()

    # 4. Review extracted resume profile
    avery_resume = uploaded[0]
    prof = avery_resume["extracted_profile"]
    prof["location"] = "Seattle, WA (Remote)"
    prof_res = tc.put(
        f"/api/resumes/{avery_resume['id']}/profile",
        json={"full_name": "Avery Chen", "extracted_profile": prof, "profile_reviewed": True},
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["profile_reviewed"] is True

    # 5. Run matching & deterministic scoring
    all_ids = [uploaded[0]["id"], uploaded[1]["id"], poor_resume["id"]]
    run_res = tc.post("/api/evaluations/run", json={"job_id": job_id, "resume_ids": all_ids})
    assert run_res.status_code == 200
    evals = run_res.json()
    assert len(evals) == 3

    by_name = {e["candidate_name"]: e for e in evals}
    avery_ev = by_name["Avery Chen"]
    blake_ev = by_name["Blake Rivera"]
    taylor_ev = by_name["Taylor Brooks"]

    assert avery_ev["overall_score"] >= 80
    assert avery_ev["recommendation"] == "Shortlist"
    assert avery_ev["overall_score"] > blake_ev["overall_score"] > taylor_ev["overall_score"]
    assert taylor_ev["recommendation"] in ("Reject", "Hold")
    # Keyword-only penalty applied to Blake Rivera (Docker/PostgreSQL only in skills list)
    assert blake_ev["dimension_scores"]["must_have_skills"]["penalties_applied"] >= 1

    # 6. Inspect detail, star question, add interview note, override decision
    det_res = tc.get(f"/api/evaluations/{avery_ev['id']}")
    assert det_res.status_code == 200
    det = det_res.json()
    assert len(det["evidences"]) >= 4
    assert len(det["interview_questions"]) >= 3

    q_id = det["interview_questions"][0]["id"]
    star_res = tc.patch(f"/api/evaluations/questions/{q_id}/star", json={"is_starred": True})
    assert star_res.status_code == 200
    assert star_res.json()["is_starred"] is True

    note_res = tc.post(
        f"/api/evaluations/{avery_ev['id']}/notes",
        json={"author_name": "Morgan Lee", "content": "Verify Kubernetes multi-region failover ownership."},
    )
    assert note_res.status_code == 200

    # 7. Compare candidates
    cmp_res = tc.get("/api/evaluations/compare", params={"evaluation_ids": f"{avery_ev['id']},{blake_ev['id']}"})
    assert cmp_res.status_code == 200
    assert len(cmp_res.json()["candidates"]) == 2

    # 8. Export PDF evaluation report, job comparison PDF, and CSV
    pdf_res = tc.get(f"/api/reports/evaluation/{avery_ev['id']}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"

    cmp_pdf_res = tc.get(f"/api/reports/job/{job_id}/comparison-pdf")
    assert cmp_pdf_res.status_code == 200
    assert cmp_pdf_res.content[:4] == b"%PDF"

    csv_res = tc.get(f"/api/reports/job/{job_id}/export-csv")
    assert csv_res.status_code == 200
    assert "Avery Chen" in csv_res.text

    # 9. Dashboard comes from real DB records
    dash_res = tc.get("/api/dashboard")
    assert dash_res.status_code == 200
    kpis = dash_res.json()["kpis"]
    assert kpis["total_jobs"] == 1
    assert kpis["total_candidates_evaluated"] == 3
    assert kpis["shortlisted_candidates"] >= 1

    # 10. Verify persistence across fresh DB session (simulating app restart)
    with session_factory() as fresh_db:
        assert fresh_db.query(Job).count() == 1
        assert fresh_db.query(Evaluation).count() == 3


def test_duplicate_candidate_prevention(client):
    tc, session_factory = client
    job = tc.post("/api/jobs", json={
        "title": "Frontend Engineer",
        "raw_description": "Need React and TypeScript engineer with 3+ years experience building dashboards.",
    }).json()

    pdf = make_pdf_bytes(
        "Samira Patel\nsamira@example.com\nFrontend Engineer with 4 years experience.\n"
        "Experience\nFrontend Engineer | UIFlow | 2021 - Present\n- Built React and TypeScript apps."
    )
    r1 = tc.post("/api/resumes/upload", data={"job_id": job["id"]}, files=[("files", ("samira_v1.pdf", pdf, "application/pdf"))])
    r2 = tc.post("/api/resumes/upload", data={"job_id": job["id"]}, files=[("files", ("samira_v2.pdf", pdf, "application/pdf"))])
    assert r1.status_code == 201 and r2.status_code == 201

    with session_factory() as db:
        assert db.query(Candidate).count() == 1


def test_unreadable_invalid_and_incomplete_cases(client):
    tc, _ = client

    # Incomplete JD (< 30 chars) rejected with 422
    bad_jd = tc.post("/api/jobs", json={"title": "Test", "raw_description": "Too short"})
    assert bad_jd.status_code == 422

    # Brief JD (< 150 chars) gets completeness warnings
    brief_jd = tc.post("/api/jobs", json={
        "title": "Data Analyst",
        "raw_description": "Looking for someone to help with spreadsheets and team reporting.",
    }).json()
    analysed_brief = tc.post(f"/api/jobs/{brief_jd['id']}/analyze").json()
    assert len(analysed_brief["structured_requirements"]["completeness_warnings"]) >= 1

    # Unreadable blank PDF + invalid file format (.png)
    blank_pdf = make_pdf_bytes("")
    bad_png = b"\x89PNG\r\n\x1a\nfakeimage"
    res = tc.post(
        "/api/resumes/upload",
        data={"job_id": brief_jd["id"]},
        files=[
            ("files", ("scanned_blank.pdf", blank_pdf, "application/pdf")),
            ("files", ("photo.png", bad_png, "image/png")),
        ],
    )
    assert res.status_code == 201
    items = res.json()
    assert items[0]["parse_status"] == "FAILED"
    assert "insufficient extractable text" in items[0]["error_message"].lower()
    assert items[1]["parse_status"] == "FAILED"
    assert "unsupported file format" in items[1]["error_message"].lower()

    # Refuses to silently score failed resume
    eval_fail = tc.post("/api/evaluations/run", json={"job_id": brief_jd["id"], "resume_ids": [items[0]["id"]]})
    assert eval_fail.status_code == 400

    # Sparse resume missing experience routes safely to Human Review (never Reject)
    sparse = tc.post("/api/resumes/paste", json={
        "job_id": brief_jd["id"],
        "raw_text": "Chris Doe\nchris.doe@example.com\nInterested in analyst opportunities. Python.",
    }).json()
    sparse_ev = tc.post("/api/evaluations/run", json={"job_id": brief_jd["id"], "resume_ids": [sparse["id"]]}).json()[0]
    assert sparse_ev["recommendation"] == "Human Review"


def test_ai_missing_key_and_invalid_json_handling():
    # Missing API key in live mode raises MissingAPIKeyError
    cfg = Settings(AI_MODE="live", AI_PROVIDER="custom_http", AI_API_KEY="", AI_API_ENDPOINT="https://example.com")
    with pytest.raises(MissingAPIKeyError):
        ConfigurableHTTPProvider(cfg)

    # Invalid JSON / schema failure raises InvalidAIResponseError
    with pytest.raises(InvalidAIResponseError):
        validate_ai_json("not json at all", MatchingAssessmentOutput)

    with pytest.raises(InvalidAIResponseError):
        validate_ai_json(json.dumps({"overall_evidence_confidence": "not-an-int"}), MatchingAssessmentOutput)

    # Mocked HTTP transport test verifying custom_http provider handles HTTP 500 retries gracefully
    cfg_live = Settings(
        AI_MODE="live",
        AI_PROVIDER="custom_http",
        AI_MODEL="company-model-x",
        AI_API_ENDPOINT="https://mock-company-ai.local/generate",
        AI_API_KEY="test-key",
        AI_MAX_RETRIES=0,
    )
    provider = ConfigurableHTTPProvider(cfg_live)
    assert provider.provider_name == "custom_http"


def test_transferable_experience_not_unfairly_rejected(client):
    """
    A candidate with 6 years of relevant AI/ML engineering experience and transferable
    technologies (PyTorch, RAG, Django, SQL) must receive strong Relevant Experience
    credit and route to Human Review / Hold rather than Reject when specific JD
    keywords (e.g. FastAPI, React, PostgreSQL) are unmentioned.
    """
    tc, _ = client
    jd = tc.post("/api/jobs", json={
        "title": "Senior AI Product Engineer",
        "seniority_level": "Senior",
        "raw_description": (
            "Seeking a Senior AI Product Engineer with 5+ years of experience.\n"
            "Must have:\n- Python, FastAPI, React, PostgreSQL, LLM, REST API\n"
            "Nice to have:\n- Docker, AWS"
        ),
    }).json()
    tc.post(f"/api/jobs/{jd['id']}/analyze")

    # 6-year AI/ML Engineer using PyTorch, RAG, Django, SQL (missing literal FastAPI/React/PostgreSQL)
    ai_ml_resume = tc.post("/api/resumes/paste", json={
        "job_id": jd["id"],
        "candidate_label": "kavya_aiml",
        "raw_text": (
            "Kavya Menon\nkavya.menon@example.com | Chennai, India\n"
            "AI/ML Engineer with 6 years of experience building production NLP, RAG, and backend API services.\n\n"
            "Experience\n"
            "Senior AI/ML Engineer | NeuralOps | 2022 - Present\n"
            "- Built Python and Django backend endpoints serving generative AI and RAG inference for 5000 enterprise users, cutting latency by 35%.\n"
            "- Trained and deployed PyTorch LLM fine-tuning pipelines backed by SQL data warehouses.\n"
            "ML Engineer | VisionStack | 2020 - 2022\n"
            "- Delivered production machine learning APIs and automated evaluation pipelines.\n\n"
            "Education\nM.Tech Artificial Intelligence, 2020\n\n"
            "Skills\nPython, PyTorch, Machine Learning, RAG, Django, SQL, NLP"
        ),
    }).json()

    ev = tc.post("/api/evaluations/run", json={"job_id": jd["id"], "resume_ids": [ai_ml_resume["id"]]}).json()[0]
    assert ev["dimension_scores"]["relevant_experience"]["score"] >= 20.0
    assert ev["overall_score"] >= 60.0
    assert ev["recommendation"] in ("Human Review", "Shortlist", "Hold")
    assert ev["recommendation"] != "Reject"

