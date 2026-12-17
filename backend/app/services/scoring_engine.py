from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from app.schemas import (
    ExtractedResumeProfile,
    MatchingAssessmentOutput,
    StructuredJobRequirements,
)


DIMENSION_WEIGHTS = {
    "must_have_skills": 30.0,
    "relevant_experience": 25.0,
    "domain_fit": 15.0,
    "evidence_of_impact": 15.0,
    "nice_to_have_skills": 10.0,
    "stability_constraints": 5.0,
}


@dataclass
class DeterministicScoreResult:
    overall_score: float
    confidence_score: int
    recommendation: str
    recommendation_rationale: str
    status: str
    dimension_scores: Dict[str, Any]


def _classify_weight(classification: str, keyword_only: bool) -> float:
    """
    Weight evidence fairly:
    - Direct demonstrated experience/project proof: 1.0
    - Partial (transferable/adjacent technology with context): 0.65
    - Partial (keyword-only listing without project/experience proof): 0.35
    - Unclear: 0.30
    - Missing evidence: 0.0
    """
    if keyword_only:
        return 0.35
    if classification == "Direct":
        return 1.0
    if classification == "Partial":
        return 0.65
    if classification == "Unclear":
        return 0.30
    return 0.0


def compute_explainable_score(
    requirements: StructuredJobRequirements,
    profile: ExtractedResumeProfile,
    assessment: MatchingAssessmentOutput,
) -> DeterministicScoreResult:
    """
    Deterministic Python weighted scoring engine (100 points total).
    The LLM provides structured evidence classification, transferable skill mapping,
    and role relevance assessment; Python computes all numeric scores and recommendations
    using transparent, non-punitive rules.
    """
    evidences = assessment.evidences

    # 1. Must-have skills (30 points)
    must_evidences = [e for e in evidences if e.requirement_category == "must_have"]
    keyword_penalties_must = sum(1 for e in must_evidences if e.is_keyword_only_without_context)
    if must_evidences:
        raw_ratio = sum(
            _classify_weight(e.classification, e.is_keyword_only_without_context)
            for e in must_evidences
        ) / len(must_evidences)
        must_score = round(raw_ratio * DIMENSION_WEIGHTS["must_have_skills"], 1)
        must_direct = sum(
            1
            for e in must_evidences
            if e.classification == "Direct" and not e.is_keyword_only_without_context
        )
        must_partial = sum(1 for e in must_evidences if e.classification == "Partial")
        must_missing = sum(1 for e in must_evidences if e.classification == "Missing")
        must_coverage = (must_direct + 0.5 * must_partial) / len(must_evidences)
        must_formula = (
            f"{must_direct} direct (100%), {must_partial} transferable/partial, "
            f"{must_missing} unmentioned (missing evidence) across {len(must_evidences)} requirements"
            + (
                f"; keyword-only penalty on {keyword_penalties_must} item(s)"
                if keyword_penalties_must
                else ""
            )
        )
    else:
        raw_ratio = 0.65
        must_score = 19.5
        must_coverage = 0.65
        must_direct = 0
        must_partial = 0
        must_missing = 0
        must_formula = (
            "Job description listed no explicit must-have skills; baseline partial credit applied pending review."
        )

    # 2. Relevant experience (25 points)
    # Driven by documented years, role depth, and holistic role relevance—NOT crushed by exact keyword misses.
    exp_evidences = [e for e in evidences if e.requirement_category == "experience"]
    req_years = requirements.required_years_min
    cand_years = profile.years_of_experience
    exp_count = len(profile.professional_experience)

    if exp_count == 0 and cand_years == 0:
        exp_score = 5.0
        exp_formula = "No structured employment history extracted; minimal baseline applied and flagged for human review."
    else:
        if req_years > 0:
            years_ratio = min(cand_years / req_years, 1.15)
            base_exp_ratio = min(years_ratio, 1.0)
        else:
            base_exp_ratio = min(cand_years / 5.0, 1.0) if cand_years > 0 else 0.55

        role_rel = assessment.role_relevance_assessment
        # Consistency guard: if candidate has substantial direct/transferable must-have alignment,
        # role relevance cannot be treated as unrelated "Low".
        if role_rel == "Low" and must_evidences and raw_ratio >= 0.40:
            role_rel = "Moderate"
        elif role_rel == "Moderate" and must_evidences and raw_ratio == 0 and assessment.domain_fit_assessment == "Weak":
            role_rel = "Low"

        rel_map = {"High": 1.0, "Moderate": 0.85, "Unclear": 0.70, "Low": 0.35}
        relevance_mod = rel_map.get(role_rel, 0.85)

        # Avoid double-penalizing years gap (base_exp_ratio already scales cand_years / req_years)
        exp_class_mod = 1.0
        if exp_evidences and exp_evidences[0].classification == "Unclear":
            exp_class_mod = 0.75

        depth_bonus = 0.08 if exp_count >= 2 else 0.0
        final_exp_ratio = min(1.0, (base_exp_ratio * exp_class_mod + depth_bonus) * relevance_mod)
        exp_score = round(final_exp_ratio * DIMENSION_WEIGHTS["relevant_experience"], 1)
        exp_formula = (
            f"{cand_years:.1f} yrs documented vs {req_years:.0f}+ yrs target across {exp_count} role(s); "
            f"role relevance assessed as {role_rel}."
        )

    # 3. Domain / problem fit (15 points)
    domain_map = {"Strong": 0.93, "Moderate": 0.72, "Weak": 0.25, "Unclear": 0.45}
    dom_ratio = domain_map.get(assessment.domain_fit_assessment, 0.60)
    domain_score = round(dom_ratio * DIMENSION_WEIGHTS["domain_fit"], 1)
    domain_formula = f"Domain/problem fit classified as {assessment.domain_fit_assessment} ({int(dom_ratio * 100)}% of 15 pts)."

    # 4. Evidence of impact (15 points)
    impact_map = {"Strong": 0.90, "Moderate": 0.68, "Weak": 0.30, "Unclear": 0.40}
    imp_ratio = impact_map.get(assessment.impact_assessment, 0.55)
    quantified_bonus = min(len(profile.measurable_accomplishments) * 0.03, 0.10)
    final_imp_ratio = min(1.0, imp_ratio + quantified_bonus)
    impact_score = round(final_imp_ratio * DIMENSION_WEIGHTS["evidence_of_impact"], 1)
    impact_formula = (
        f"Impact classified as {assessment.impact_assessment} with {len(profile.measurable_accomplishments)} "
        "quantified accomplishment(s)."
    )

    # 5. Nice-to-have skills (10 points)
    nice_evidences = [e for e in evidences if e.requirement_category == "nice_to_have"]
    if nice_evidences:
        nice_ratio = sum(
            _classify_weight(e.classification, e.is_keyword_only_without_context)
            for e in nice_evidences
        ) / len(nice_evidences)
        nice_score = round(nice_ratio * DIMENSION_WEIGHTS["nice_to_have_skills"], 1)
        nice_direct = sum(1 for e in nice_evidences if e.classification == "Direct")
        nice_formula = f"{nice_direct} direct matches out of {len(nice_evidences)} preferred skills."
    else:
        nice_score = 7.0
        nice_formula = "No separate preferred skills listed; standard credit applied."

    # 6. Stability / practical constraints (5 points)
    const_map = {"Aligned": 1.0, "MinorRisk": 0.75, "Unclear": 0.65, "Mismatch": 0.25}
    const_ratio = const_map.get(assessment.practical_constraints_assessment, 0.75)
    stability_score = round(const_ratio * DIMENSION_WEIGHTS["stability_constraints"], 1)
    stability_formula = (
        f"Practical constraints & timeline clarity assessed as {assessment.practical_constraints_assessment}."
    )

    total_score = round(
        must_score + exp_score + domain_score + impact_score + nice_score + stability_score,
        1,
    )
    total_score = max(0.0, min(100.0, total_score))

    # Confidence calculation combining AI evidence confidence and resume completeness
    unclear_count = sum(1 for e in evidences if e.classification == "Unclear")
    confidence = assessment.overall_evidence_confidence
    if not profile.professional_experience:
        confidence = min(confidence, 55)
    if unclear_count >= 2:
        confidence = min(confidence, 64)
    confidence = max(25, min(98, confidence))

    # Transparent, Non-Punitive Recruiter Recommendation Rules
    missing_must_count = sum(1 for e in must_evidences if e.classification == "Missing")
    profile_incomplete = len(profile.professional_experience) == 0 and len(profile.projects) == 0
    strong_relevant_exp = (
        exp_score >= 16.0 or assessment.role_relevance_assessment == "High"
    )

    if confidence < 65 or unclear_count >= 2 or profile_incomplete:
        recommendation = "Human Review"
        rationale = (
            f"Routed to Human Review (score {total_score}/100, confidence {confidence}%, "
            f"unclear items: {unclear_count}, incomplete profile: {profile_incomplete}). "
            "TalentMatch AI never rejects candidates from uncertain or incomplete resume data."
        )
        status = "Needs Review"
    elif (
        total_score >= 76
        and (must_coverage >= 0.55 or (must_score >= 16.5 and exp_score >= 20.0))
        and confidence >= 70
    ):
        if missing_must_count >= 2 or (assessment.uncertainties and total_score < 82):
            recommendation = "Human Review"
            rationale = (
                f"Strong overall alignment ({total_score}/100; Experience {exp_score}/25, Must-have {must_score}/30) "
                f"with {missing_must_count} unmentioned requirement(s) and {len(assessment.uncertainties)} item(s) "
                "to confirm with a human reviewer before advancing."
            )
            status = "Needs Review"
        else:
            recommendation = "Shortlist"
            rationale = (
                f"Strong evidence across core requirements ({total_score}/100, confidence {confidence}%; "
                f"Must-have {must_score}/30, Experience {exp_score}/25). "
                "Recommended for shortlist with targeted interview verification of any remaining gaps."
            )
            status = "Complete"
    elif total_score >= 60 or (strong_relevant_exp and total_score >= 50):
        recommendation = "Human Review"
        rationale = (
            f"Solid relevant experience ({exp_score}/25) and overall alignment ({total_score}/100, Must-have {must_score}/30), "
            f"with {missing_must_count} requirement(s) lacking explicit resume evidence. "
            "Recommended for Human Review rather than rejection — unmentioned skills reflect missing evidence, not proven inability."
        )
        status = "Needs Review" if missing_must_count >= 1 else "Complete"
    elif total_score >= 45 or strong_relevant_exp or must_score >= 15.0:
        recommendation = "Hold"
        rationale = (
            f"Partial alignment ({total_score}/100; Experience {exp_score}/25, Must-have {must_score}/30) "
            f"with {missing_must_count} requirement(s) lacking explicit evidence. "
            "Place on Hold / consider for adjacent roles rather than rejecting outright."
        )
        status = "Complete"
    else:
        recommendation = "Reject"
        rationale = (
            f"Low overall alignment ({total_score}/100; Must-have {must_score}/30, Experience {exp_score}/25) "
            f"backed by high evidence confidence ({confidence}%) showing unrelated experience and {missing_must_count} "
            "unmet core requirement(s)."
        )
        status = "Complete"

    dimension_scores = {
        "must_have_skills": {
            "label": "Must-have skills",
            "score": must_score,
            "max_score": 30,
            "percentage": round((must_score / 30) * 100, 1),
            "formula": must_formula,
            "penalties_applied": keyword_penalties_must,
        },
        "relevant_experience": {
            "label": "Relevant experience",
            "score": exp_score,
            "max_score": 25,
            "percentage": round((exp_score / 25) * 100, 1),
            "formula": exp_formula,
            "penalties_applied": 0,
        },
        "domain_fit": {
            "label": "Domain / problem fit",
            "score": domain_score,
            "max_score": 15,
            "percentage": round((domain_score / 15) * 100, 1),
            "formula": domain_formula,
            "penalties_applied": 0,
        },
        "evidence_of_impact": {
            "label": "Evidence of impact",
            "score": impact_score,
            "max_score": 15,
            "percentage": round((impact_score / 15) * 100, 1),
            "formula": impact_formula,
            "penalties_applied": 0,
        },
        "nice_to_have_skills": {
            "label": "Nice-to-have skills",
            "score": nice_score,
            "max_score": 10,
            "percentage": round((nice_score / 10) * 100, 1),
            "formula": nice_formula,
            "penalties_applied": 0,
        },
        "stability_constraints": {
            "label": "Stability / constraints",
            "score": stability_score,
            "max_score": 5,
            "percentage": round((stability_score / 5) * 100, 1),
            "formula": stability_formula,
            "penalties_applied": 0,
        },
    }

    return DeterministicScoreResult(
        overall_score=total_score,
        confidence_score=confidence,
        recommendation=recommendation,
        recommendation_rationale=rationale,
        status=status,
        dimension_scores=dimension_scores,
    )
