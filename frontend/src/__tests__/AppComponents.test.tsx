import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ScoreProgressBar } from "../components/ScoreProgressBar";
import { StatusBadge } from "../components/StatusBadge";
import { CandidateComparisonModal } from "../components/CandidateComparisonModal";
import { OverviewPage } from "../pages/OverviewPage";
import { RecruiterProvider } from "../context/RecruiterContext";
import { systemApi } from "../api/client";

describe("TalentMatch UI Components", () => {
  it("renders semantic status badges", () => {
    render(
      <div>
        <StatusBadge label="Shortlist" />
        <StatusBadge label="Human Review" />
        <StatusBadge label="FAILED" />
      </div>
    );
    expect(screen.getByText("Shortlist")).toBeInTheDocument();
    expect(screen.getByText("Human Review")).toBeInTheDocument();
    expect(screen.getByText("FAILED")).toBeInTheDocument();
  });

  it("renders deterministic score progress bar with formula", () => {
    render(
      <ScoreProgressBar
        label="Must-have skills"
        score={28}
        maxScore={30}
        formula="4 direct across 4 skills"
      />
    );
    expect(screen.getByText("Must-have skills")).toBeInTheDocument();
    expect(screen.getByText("28 / 30")).toBeInTheDocument();
    expect(screen.getByText("4 direct across 4 skills")).toBeInTheDocument();
  });

  it("renders side-by-side comparison modal", () => {
    const mockCandidate = (id: string, name: string, score: number) => ({
      id,
      job_id: "j1",
      job_title: "Senior Product Designer",
      candidate_id: `c-${id}`,
      candidate_code: `TM-${id}`,
      candidate_name: name,
      resume_id: `r-${id}`,
      overall_score: score,
      confidence_score: 90,
      recommendation: "Shortlist" as const,
      recruiter_override_decision: null,
      status: "Complete",
      dimension_scores: {
        must_have_skills: {
          label: "Must-have skills",
          score: 28,
          max_score: 30,
          percentage: 93,
          formula: "ok",
          penalties_applied: 0,
        },
      },
      skill_gaps: ["Accessibility depth"],
      uncertainties: [],
      is_demo: false,
      created_at: new Date().toISOString(),
      recommendation_rationale: "Strong fit",
      strengths: ["Design systems"],
      matched_skills: ["Figma"],
      partial_skills: [],
      missing_skills: [],
      relevant_experience_summary: [],
      project_evidence_summary: [],
      ai_explanation: "Aligned",
      recruiter_decision_notes: null,
      ai_provider_used: "mock",
      ai_model_used: "mock-v1",
      candidate_location: null,
      candidate_availability: null,
      extracted_profile: {},
      evidences: [],
      interview_questions: [],
      interview_notes: [],
    });

    render(
      <CandidateComparisonModal
        jobTitle="Senior Product Designer"
        candidates={[mockCandidate("1", "Priya Shah", 92), mockCandidate("2", "Jordan Kim", 86)]}
        onClose={() => {}}
      />
    );
    expect(screen.getByText("Side-by-side evaluation")).toBeInTheDocument();
    expect(screen.getByText("Priya Shah")).toBeInTheDocument();
    expect(screen.getByText("Jordan Kim")).toBeInTheDocument();
  });

  it("renders OverviewPage KPIs from backend API", async () => {
    vi.spyOn(systemApi, "dashboard").mockResolvedValue({
      kpis: {
        total_jobs: 2,
        active_jobs: 2,
        total_candidates_evaluated: 5,
        shortlisted_candidates: 3,
        human_review_candidates: 2,
        hold_candidates: 0,
        reject_candidates: 0,
        average_match_score: 84.5,
      },
      recommendation_distribution: [{ name: "Shortlist", value: 3 }],
      evaluation_trend: [{ date: "Dec 14", evaluations: 5 }],
      recent_activity: [],
      active_job_openings: [],
      recent_evaluations: [],
    });

    localStorage.setItem(
      "talentmatch_recruiter_session",
      JSON.stringify({ name: "Saranyaa M", email: "saranyaa@example.com", role: "Recruiting Lead" })
    );

    render(
      <RecruiterProvider>
        <MemoryRouter>
          <OverviewPage />
        </MemoryRouter>
      </RecruiterProvider>
    );

    expect(await screen.findByText(/Saranyaa/)).toBeInTheDocument();
    expect(screen.getByText("Avg 84.5/100")).toBeInTheDocument();
  });
});
