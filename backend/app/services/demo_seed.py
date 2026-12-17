from __future__ import annotations

from typing import Dict

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    ActivityLog,
    Candidate,
    Evaluation,
    EvaluationEvidence,
    InterviewNote,
    InterviewQuestion,
    Job,
    Resume,
)
from app.services.ai_provider import get_ai_provider
from app.services.document_parser import compute_content_hash, derive_dedup_key
from app.services.scoring_engine import compute_explainable_score


DEMO_JOBS = [
    {
        "title": "Senior Product Designer",
        "department": "Product & Design",
        "seniority_level": "Senior - IC",
        "employment_type": "Full-time",
        "location": "Remote - US",
        "raw_description": (
            "We are looking for a Senior Product Designer with 6+ years of experience shaping B2B SaaS workflows "
            "used by teams managing complex analytics data.\n\n"
            "Must-have requirements:\n"
            "- Figma, Design Systems, Product Discovery, and User Research\n"
            "- Proven track record shipping B2B SaaS products\n\n"
            "Nice-to-have skills:\n"
            "- Accessibility (WCAG), Prototyping, Data Visualization\n\n"
            "Responsibilities:\n"
            "- Lead end-to-end design for core platform workflows\n"
            "- Translate customer insights into product strategy and interaction models\n"
            "- Build and evolve a coherent design system\n"
            "- Work closely with engineering through delivery and iteration\n"
            "Education: Bachelor's degree in Design, HCI, or equivalent practical experience."
        ),
    },
    {
        "title": "Staff Platform Engineer",
        "department": "Engineering",
        "seniority_level": "Staff",
        "employment_type": "Full-time",
        "location": "Hybrid - Seattle",
        "raw_description": (
            "Seeking a Staff Platform Engineer with 7+ years of experience architecting scalable cloud platforms.\n\n"
            "Required:\n"
            "- Python, PostgreSQL, Kubernetes, Docker, AWS, System Design\n"
            "- Experience leading multi-team infrastructure reliability initiatives\n\n"
            "Preferred:\n"
            "- Terraform, FastAPI, CI/CD observability\n\n"
            "Responsibilities:\n"
            "- Architect multi-tenant distributed services and database reliability\n"
            "- Drive platform performance and deployment automation"
        ),
    },
]

DEMO_RESUMES = [
    {
        "job_idx": 0,
        "code": "TM-4821",
        "text": (
            "Priya Shah\n"
            "priya.shah.demo@example.com | Seattle, WA | Availability: 4 weeks notice\n"
            "Senior Product Designer with 7 years of experience designing B2B SaaS analytics workflows and enterprise design systems.\n\n"
            "Experience\n"
            "Senior Product Designer | MetricFlow | 2022 - Present\n"
            "- Led 14 user interviews and product discovery for a 5k-seat B2B SaaS analytics platform, increasing weekly active workflows by 28%.\n"
            "- Contributed 32 reusable components to the shared Figma design system, cutting engineering handoff defects by 35%.\n"
            "Product Designer | CloudDeck | 2019 - 2022\n"
            "- Redesigned onboarding and reporting workflows using Figma prototyping and user research.\n"
            "Design Consultant | Studio North | 2021 - 2021\n"
            "- Advised early-stage SaaS founders on inclusive design patterns.\n\n"
            "Projects\n"
            "Admin Workflow Redesign: Owned end-to-end Figma prototypes and user research, reducing setup time by 42%.\n\n"
            "Education\n"
            "B.Des Interaction Design, Westlake Institute, 2018\n\n"
            "Skills\n"
            "Figma, Design Systems, Product Discovery, User Research, B2B SaaS, Prototyping, Accessibility"
        ),
    },
    {
        "job_idx": 0,
        "code": "TM-4818",
        "text": (
            "Jordan Kim\n"
            "jordan.kim.demo@example.com | Remote - US | Availability: 2 weeks notice\n"
            "Product Designer with 6 years of experience building B2B SaaS data visualization and workflow tools.\n\n"
            "Experience\n"
            "Lead Product Designer | DataBridge | 2021 - Present\n"
            "- Drove product discovery and user research across 20+ enterprise accounts using Figma and interactive prototyping.\n"
            "- Built core Data Visualization dashboards in B2B SaaS analytics, improving retention by 18%.\n"
            "Product Designer | PulseOps | 2019 - 2021\n"
            "- Maintained component specs in Figma and partnered with frontend engineers.\n\n"
            "Education\n"
            "B.S. Human-Computer Interaction, 2019\n\n"
            "Skills\n"
            "Figma, Product Discovery, User Research, B2B SaaS, Data Visualization, Design Systems"
        ),
    },
    {
        "job_idx": 0,
        "code": "TM-4802",
        "text": (
            "Alex Morgan\n"
            "alex.morgan.demo@example.com | Austin, TX | Availability: Immediate\n"
            "Product Designer with 4 years of experience in SaaS web applications.\n\n"
            "Experience\n"
            "Product Designer | ClearTask | 2022 - Present\n"
            "- Created Figma wireframes and conducted usability sessions for B2B SaaS task automation.\n"
            "UI Designer | BrightWave | 2020 - 2022\n"
            "- Designed responsive marketing and dashboard interfaces.\n\n"
            "Skills\n"
            "Figma, Prototyping, B2B SaaS, Design Systems"
        ),
    },
    {
        "job_idx": 1,
        "code": "TM-4790",
        "text": (
            "Elena Vance\n"
            "elena.vance.demo@example.com | Seattle, WA | Availability: 3 weeks notice\n"
            "Staff Platform Engineer with 8 years of experience building Python and Kubernetes infrastructure on AWS.\n\n"
            "Experience\n"
            "Staff Platform Engineer | ScaleCore | 2021 - Present\n"
            "- Architected Python FastAPI microservices and PostgreSQL clusters on AWS Kubernetes (EKS), reducing p99 latency by 45%.\n"
            "- Standardized Docker and Terraform CI/CD pipelines across 18 engineering squads.\n"
            "Senior Backend Engineer | FinStack | 2017 - 2021\n"
            "- Built high-throughput Python and PostgreSQL ledger pipelines.\n\n"
            "Education\n"
            "M.S. Computer Science, 2017\n\n"
            "Skills\n"
            "Python, PostgreSQL, Kubernetes, Docker, AWS, System Design, Terraform, FastAPI, CI/CD"
        ),
    },
]


def seed_demo_workspace(db: Session) -> Dict[str, int]:
    """
    Populate clearly marked optional demo data using the real pipeline
    (AI extraction + deterministic Python scoring + DB persistence).
    """
    existing_demo = db.query(Job).filter(Job.is_demo.is_(True)).count()
    if existing_demo > 0:
        return {"jobs_created": 0, "evaluations_created": 0, "already_seeded": 1}

    provider = get_ai_provider(get_settings())
    created_jobs = []

    for jd in DEMO_JOBS:
        analysis = provider.analyze_job_description(
            jd["title"], jd["seniority_level"], jd["raw_description"]
        )
        job = Job(
            title=jd["title"],
            department=jd["department"],
            seniority_level=jd["seniority_level"],
            employment_type=jd["employment_type"],
            location=jd["location"],
            raw_description=jd["raw_description"],
            structured_requirements=analysis.data.model_dump(),
            analysis_status="ANALYSED",
            requirements_reviewed=True,
            status="ACTIVE",
            is_demo=True,
        )
        db.add(job)
        db.flush()
        created_jobs.append(job)
        db.add(ActivityLog(
            event_type="job_created",
            title="Demo role created & analysed",
            subtitle=f"{job.title} · {job.department}",
            entity_type="job",
            entity_id=job.id,
            is_demo=True,
        ))

    eval_count = 0
    for item in DEMO_RESUMES:
        job = created_jobs[item["job_idx"]]
        raw_text = item["text"]
        prof_res = provider.extract_resume_profile(raw_text)
        profile = prof_res.data
        dedup_key = derive_dedup_key(raw_text, profile.email)

        cand = Candidate(
            candidate_code=item["code"],
            full_name=profile.full_name,
            email=profile.email,
            phone=profile.phone,
            location=profile.location,
            availability=profile.availability,
            dedup_key=dedup_key,
            is_demo=True,
        )
        db.add(cand)
        db.flush()

        resume = Resume(
            candidate_id=cand.id,
            job_id=job.id,
            file_name=f"{profile.full_name.lower().replace(' ', '_')}_demo_resume.pdf",
            file_type="pdf",
            file_size_bytes=len(raw_text.encode("utf-8")),
            page_count=2,
            content_hash=compute_content_hash(raw_text),
            raw_text=raw_text,
            extracted_profile=profile.model_dump(),
            parse_status="EXTRACTED",
            profile_reviewed=True,
            is_demo=True,
        )
        db.add(resume)
        db.flush()

        from app.schemas import StructuredJobRequirements
        req_model = StructuredJobRequirements.model_validate(job.structured_requirements)
        match_res = provider.evaluate_candidate(job.title, req_model, profile, raw_text)
        score_res = compute_explainable_score(req_model, profile, match_res.data)
        q_res = provider.generate_interview_questions(job.title, req_model, profile, match_res.data)

        evaluation = Evaluation(
            job_id=job.id,
            candidate_id=cand.id,
            resume_id=resume.id,
            overall_score=score_res.overall_score,
            confidence_score=score_res.confidence_score,
            recommendation=score_res.recommendation,
            recommendation_rationale=score_res.recommendation_rationale,
            status=score_res.status,
            dimension_scores=score_res.dimension_scores,
            strengths=match_res.data.strengths,
            skill_gaps=match_res.data.skill_gaps,
            uncertainties=match_res.data.uncertainties,
            matched_skills=match_res.data.matched_skills,
            partial_skills=match_res.data.partial_skills,
            missing_skills=match_res.data.missing_skills,
            relevant_experience_summary=match_res.data.relevant_experience_summary,
            project_evidence_summary=match_res.data.project_evidence_summary,
            ai_explanation=match_res.data.ai_explanation,
            ai_provider_used=match_res.provider_name,
            ai_model_used=match_res.model_name,
            is_demo=True,
        )
        db.add(evaluation)
        db.flush()

        for ev in match_res.data.evidences:
            db.add(EvaluationEvidence(
                evaluation_id=evaluation.id,
                requirement_text=ev.requirement_text,
                requirement_category=ev.requirement_category,
                classification=ev.classification,
                resume_evidence_excerpt=ev.resume_evidence_excerpt,
                match_explanation=ev.match_explanation,
                confidence=ev.confidence,
                distinction_note=ev.distinction_note,
                is_explicit_in_resume=ev.is_explicit_in_resume,
            ))

        for q in q_res.data.questions:
            db.add(InterviewQuestion(
                evaluation_id=evaluation.id,
                category=q.category,
                question=q.question,
                reason_for_asking=q.reason_for_asking,
                strong_answer_indicators=q.strong_answer_indicators,
                related_requirement=q.related_requirement,
            ))

        if eval_count == 0:
            db.add(InterviewNote(
                evaluation_id=evaluation.id,
                author_name="Morgan Lee",
                content="Strong B2B workflow discovery depth. Ask about 2021 overlapping consulting engagement and accessibility metrics.",
            ))

        db.add(ActivityLog(
            event_type="evaluation_completed",
            title=f"Candidate {score_res.recommendation.lower()}",
            subtitle=f"{cand.full_name} · {job.title} ({score_res.overall_score:.0f}/100)",
            entity_type="evaluation",
            entity_id=evaluation.id,
            is_demo=True,
        ))
        eval_count += 1

    db.commit()
    return {"jobs_created": len(created_jobs), "evaluations_created": eval_count, "already_seeded": 0}


def clear_demo_workspace(db: Session) -> Dict[str, int]:
    """Delete only records flagged with is_demo=True, preserving real user data."""
    eval_del = db.query(Evaluation).filter(Evaluation.is_demo.is_(True)).delete()
    res_del = db.query(Resume).filter(Resume.is_demo.is_(True)).delete()
    cand_del = db.query(Candidate).filter(Candidate.is_demo.is_(True)).delete()
    job_del = db.query(Job).filter(Job.is_demo.is_(True)).delete()
    act_del = db.query(ActivityLog).filter(ActivityLog.is_demo.is_(True)).delete()
    db.commit()
    return {
        "jobs_deleted": job_del,
        "candidates_deleted": cand_del,
        "resumes_deleted": res_del,
        "evaluations_deleted": eval_del,
        "activity_deleted": act_del,
    }
