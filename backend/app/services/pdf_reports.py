from __future__ import annotations

import io
from typing import List

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import Evaluation, Job


BRAND_CHARCOAL = colors.HexColor("#111319")
BRAND_BLUE = colors.HexColor("#2E5BFF")
SLATE_TEXT = colors.HexColor("#374151")
MUTED_TEXT = colors.HexColor("#6B7280")
LIGHT_BG = colors.HexColor("#F7F8FA")
BORDER_GRAY = colors.HexColor("#E5E7EB")


def _build_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("TMTitle", parent=base["Heading1"], fontSize=18, textColor=BRAND_CHARCOAL, spaceAfter=4),
        "subtitle": ParagraphStyle("TMSub", parent=base["Normal"], fontSize=10, textColor=MUTED_TEXT, spaceAfter=12),
        "h2": ParagraphStyle("TMH2", parent=base["Heading2"], fontSize=12, textColor=BRAND_CHARCOAL, spaceBefore=10, spaceAfter=6),
        "body": ParagraphStyle("TMBody", parent=base["Normal"], fontSize=9.5, leading=14, textColor=SLATE_TEXT, spaceAfter=4),
        "small": ParagraphStyle("TMSmall", parent=base["Normal"], fontSize=8.5, leading=12, textColor=MUTED_TEXT),
    }


def _safe(text: str) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generate_candidate_report_pdf(evaluation: Evaluation) -> bytes:
    """Generate a downloadable PDF evaluation report from live database records."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"TalentMatch Evaluation - {evaluation.candidate.candidate_code}",
    )
    styles = _build_styles()
    story: List[object] = []

    cand = evaluation.candidate
    job = evaluation.job
    req = job.structured_requirements or {}
    profile = evaluation.resume.extracted_profile or {}

    story.append(Paragraph("TalentMatch AI · Candidate Evaluation Report", styles["small"]))
    story.append(Paragraph(f"{_safe(cand.full_name)} ({_safe(cand.candidate_code)})", styles["title"]))
    story.append(
        Paragraph(
            f"Role: <b>{_safe(job.title)}</b> · { _safe(job.department) } · { _safe(job.location) }",
            styles["subtitle"],
        )
    )

    rec_display = evaluation.recruiter_override_decision or evaluation.recommendation
    summary_table = Table(
        [
            ["Overall Match Score", "Evidence Confidence", "Recommendation", "AI Engine"],
            [
                f"{evaluation.overall_score:.1f} / 100",
                f"{evaluation.confidence_score}%",
                rec_display,
                f"{evaluation.ai_provider_used} ({evaluation.ai_model_used})",
            ],
        ],
        colWidths=[1.6 * inch, 1.5 * inch, 1.7 * inch, 2.3 * inch],
    )
    summary_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), MUTED_TEXT),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("FONTSIZE", (0, 1), (-1, 1), 11),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 1), (0, 1), BRAND_BLUE),
            ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
            ("PADDING", (0, 0), (-1, -1), 8),
        ])
    )
    story.append(summary_table)
    story.append(Spacer(1, 10))

    # Candidate Profile & Job Summary
    story.append(Paragraph("Candidate Summary", styles["h2"]))
    story.append(Paragraph(_safe(profile.get("summary") or "Extracted profile summary unavailable."), styles["body"]))
    story.append(
        Paragraph(
            f"Experience: {profile.get('years_of_experience', 0)} yrs · Location: {_safe(cand.location or 'Unspecified')} · "
            f"Availability: {_safe(cand.availability or 'Unspecified')}",
            styles["small"],
        )
    )

    story.append(Paragraph("Job Requirement Summary", styles["h2"]))
    must_skills = ", ".join(req.get("must_have_skills", []) or ["None specified"])
    nice_skills = ", ".join(req.get("nice_to_have_skills", []) or ["None specified"])
    story.append(Paragraph(f"<b>Must-have:</b> {_safe(must_skills)}", styles["body"]))
    story.append(Paragraph(f"<b>Nice-to-have:</b> {_safe(nice_skills)}", styles["body"]))

    # Weighted 6-dimension breakdown
    story.append(Paragraph("Weighted Score Breakdown (100 Points Total)", styles["h2"]))
    dim_rows = [["Dimension", "Score", "Max", "Calculation Basis"]]
    for key in [
        "must_have_skills",
        "relevant_experience",
        "domain_fit",
        "evidence_of_impact",
        "nice_to_have_skills",
        "stability_constraints",
    ]:
        dim = (evaluation.dimension_scores or {}).get(key, {})
        dim_rows.append([
            _safe(dim.get("label", key)),
            f"{dim.get('score', 0)}",
            f"{dim.get('max_score', 0)}",
            Paragraph(_safe(dim.get("formula", "")), styles["small"]),
        ])
    dim_table = Table(dim_rows, colWidths=[1.8 * inch, 0.7 * inch, 0.6 * inch, 4.0 * inch])
    dim_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, 0), 8.5),
            ("FONTSIZE", (0, 1), (-1, -1), 8.5),
            ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(dim_table)

    # Strengths, Gaps, Uncertainties
    story.append(Paragraph("Evidence-Backed Strengths", styles["h2"]))
    for s in evaluation.strengths or ["None documented."]:
        story.append(Paragraph(f"• {_safe(s)}", styles["body"]))

    story.append(Paragraph("Skill Gaps & Missing Evidence", styles["h2"]))
    for g in evaluation.skill_gaps or ["No major skill gaps identified."]:
        story.append(Paragraph(f"• {_safe(g)}", styles["body"]))

    story.append(Paragraph("Uncertainties & Items for Clarification", styles["h2"]))
    for u in evaluation.uncertainties or ["No open uncertainties flagged."]:
        story.append(Paragraph(f"• {_safe(u)}", styles["body"]))

    # Recommendation rationale
    story.append(Paragraph("Recommendation & Rationale", styles["h2"]))
    story.append(Paragraph(_safe(evaluation.recommendation_rationale), styles["body"]))
    if evaluation.recruiter_decision_notes:
        story.append(Paragraph(f"<b>Recruiter Decision Note:</b> {_safe(evaluation.recruiter_decision_notes)}", styles["body"]))

    # Evidence Excerpts
    if evaluation.evidences:
        story.append(Paragraph("Supporting Resume Evidence", styles["h2"]))
        ev_rows = [["Requirement", "Status", "Supporting Excerpt"]]
        for ev in evaluation.evidences[:12]:
            ev_rows.append([
                Paragraph(_safe(ev.requirement_text), styles["small"]),
                ev.classification,
                Paragraph(_safe(ev.resume_evidence_excerpt), styles["small"]),
            ])
        ev_table = Table(ev_rows, colWidths=[1.8 * inch, 0.9 * inch, 4.4 * inch])
        ev_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ])
        )
        story.append(ev_table)

    # Interview Questions
    if evaluation.interview_questions:
        story.append(Paragraph("Targeted Interview Questions", styles["h2"]))
        for idx, q in enumerate(evaluation.interview_questions, start=1):
            story.append(Paragraph(f"<b>{idx}. [{_safe(q.category)}] {_safe(q.question)}</b>", styles["body"]))
            story.append(Paragraph(f"Reason: {_safe(q.reason_for_asking)} | Look for: {_safe(q.strong_answer_indicators)}", styles["small"]))

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "Decision-support notice: TalentMatch AI summarizes resume evidence and does not independently verify employment history, credentials, or references. Final hiring judgment rests with the recruiter.",
            styles["small"],
        )
    )

    doc.build(story)
    return buf.getvalue()


def generate_job_comparison_pdf(job: Job, evaluations: List[Evaluation]) -> bytes:
    """Generate a job-level candidate comparison PDF from evaluated candidates."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"TalentMatch Comparison - {job.title}",
    )
    styles = _build_styles()
    story: List[object] = []

    story.append(Paragraph("TalentMatch AI · Job Candidate Comparison Report", styles["small"]))
    story.append(Paragraph(_safe(job.title), styles["title"]))
    story.append(
        Paragraph(
            f"{_safe(job.department)} · {_safe(job.seniority_level)} · {_safe(job.location)} · {len(evaluations)} candidate(s) compared",
            styles["subtitle"],
        )
    )

    rows = [["Candidate", "Overall", "Must-Have\n(/30)", "Experience\n(/25)", "Domain\n(/15)", "Impact\n(/15)", "Recommendation"]]
    for ev in evaluations:
        ds = ev.dimension_scores or {}
        rows.append([
            Paragraph(f"<b>{_safe(ev.candidate.full_name)}</b><br/>{_safe(ev.candidate.candidate_code)}", styles["small"]),
            f"{ev.overall_score:.1f}",
            f"{ds.get('must_have_skills', {}).get('score', 0)}",
            f"{ds.get('relevant_experience', {}).get('score', 0)}",
            f"{ds.get('domain_fit', {}).get('score', 0)}",
            f"{ds.get('evidence_of_impact', {}).get('score', 0)}",
            ev.recruiter_override_decision or ev.recommendation,
        ])

    comp_table = Table(rows, colWidths=[1.8 * inch, 0.7 * inch, 0.85 * inch, 0.85 * inch, 0.75 * inch, 0.75 * inch, 1.4 * inch])
    comp_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_CHARCOAL),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(comp_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph("Key Gaps & Verification Priorities by Candidate", styles["h2"]))
    for ev in evaluations:
        gaps = "; ".join(ev.skill_gaps[:3]) or "No major gaps flagged"
        unc = "; ".join(ev.uncertainties[:2]) or "None"
        story.append(
            Paragraph(
                f"<b>{_safe(ev.candidate.full_name)} ({ev.overall_score:.1f}/100):</b> Gaps: {_safe(gaps)} | Verify: {_safe(unc)}",
                styles["body"],
            )
        )

    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "Comparison is decision support only — review supporting resume excerpts before making hiring decisions.",
            styles["small"],
        )
    )
    doc.build(story)
    return buf.getvalue()
