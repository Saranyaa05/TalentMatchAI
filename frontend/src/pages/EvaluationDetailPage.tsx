import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  HelpCircle,
  MessageSquareText,
  ShieldCheck,
} from "lucide-react";
import { evaluationsApi, extractErrorMessage, reportsApi } from "../api/client";
import { ScoreProgressBar } from "../components/ScoreProgressBar";
import { StatusBadge } from "../components/StatusBadge";
import type { EvaluationDetail } from "../types";

const DIMENSION_ORDER = [
  "must_have_skills",
  "relevant_experience",
  "domain_fit",
  "evidence_of_impact",
  "nice_to_have_skills",
  "stability_constraints",
];

export const EvaluationDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [detail, setDetail] = useState<EvaluationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Recruiter human override state
  const [overrideDecision, setOverrideDecision] = useState("");
  const [overrideNotes, setOverrideNotes] = useState("");
  const [savingOverride, setSavingOverride] = useState(false);
  const [savedBanner, setSavedBanner] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    evaluationsApi
      .get(id)
      .then((res) => {
        setDetail(res);
        setOverrideDecision(res.recruiter_override_decision || res.recommendation);
        setOverrideNotes(res.recruiter_decision_notes || "");
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [id]);

  const handleSaveDecision = async () => {
    if (!detail) return;
    setSavingOverride(true);
    setSavedBanner(null);
    try {
      const updated = await evaluationsApi.override(detail.id, overrideDecision, overrideNotes);
      setDetail(updated);
      setSavedBanner("Recruiter decision saved.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSavingOverride(false);
    }
  };

  if (loading) {
    return <div className="p-8 text-xs text-slate-500">Loading evaluation details...</div>;
  }

  if (error || !detail) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-xs text-red-700">
        {error || "Evaluation not found."}
      </div>
    );
  }

  const effectiveRec = detail.recruiter_override_decision || detail.recommendation;

  return (
    <div className="space-y-6">
      {/* Header matching Figma 05 · Candidate evaluation */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            Candidate evaluation
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            {detail.candidate_name} · {detail.candidate_code} · {detail.job_title}
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => navigate(`/interviews?evaluationId=${detail.id}`)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <MessageSquareText className="h-3.5 w-3.5" />
            Interview prep
          </button>
          <a
            href={reportsApi.evaluationPdfUrl(detail.id)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8]"
          >
            <FileText className="h-3.5 w-3.5" />
            Download PDF report
          </a>
        </div>
      </div>

      {/* Candidate Summary Card */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div className="flex items-start gap-4">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-sm font-semibold text-[#2E5BFF]">
            {detail.candidate_name.slice(0, 2).toUpperCase()}
          </div>
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <h3 className="text-lg font-semibold text-slate-900">{detail.candidate_name}</h3>
              <StatusBadge label={effectiveRec} size="md" />
            </div>
            <p className="text-xs text-slate-500">
              {detail.candidate_code} · Applied to {detail.job_title}
            </p>
            <div className="flex items-center gap-3 pt-1">
              <span className="text-[11px] font-medium text-slate-500">
                Evaluation confidence
              </span>
              <div className="h-1.5 w-28 overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-[#2E5BFF]"
                  style={{ width: `${detail.confidence_score}%` }}
                />
              </div>
              <span className="text-xs font-semibold text-[#2E5BFF] tabular-nums">
                {detail.confidence_score}%
              </span>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-[#F7F8FA] px-5 py-3 text-right shrink-0">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            Overall match
          </p>
          <p className="mt-0.5 text-3xl font-bold text-slate-900 tabular-nums">
            {detail.overall_score.toFixed(1)}
            <span className="text-sm font-normal text-slate-400"> /100</span>
          </p>
          <p className="text-[11px] text-slate-500">
            Engine: {detail.ai_provider_used} ({detail.ai_model_used})
          </p>
        </div>
      </div>

      {/* 6-Dimension Weighted Scoring Breakdown */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Scoring breakdown</h3>
            <p className="text-xs text-slate-500">
              Deterministic Python weighted rubric · 100 points total
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {DIMENSION_ORDER.map((key) => {
            const dim = detail.dimension_scores?.[key];
            if (!dim) return null;
            return (
              <ScoreProgressBar
                key={key}
                label={dim.label}
                score={dim.score}
                maxScore={dim.max_score}
                formula={dim.formula}
              />
            );
          })}
        </div>
      </div>

      {/* Skill Coverage Summary Pills */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-semibold text-slate-900 mb-2">Matched skills</p>
          <div className="flex flex-wrap gap-1.5">
            {detail.matched_skills.length === 0 ? (
              <span className="text-xs text-slate-400">None</span>
            ) : (
              detail.matched_skills.map((s) => (
                <span
                  key={s}
                  className="rounded-md bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
                >
                  {s}
                </span>
              ))
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-semibold text-slate-900 mb-2">Partially matched skills</p>
          <div className="flex flex-wrap gap-1.5">
            {detail.partial_skills.length === 0 ? (
              <span className="text-xs text-slate-400">None</span>
            ) : (
              detail.partial_skills.map((s) => (
                <span
                  key={s}
                  className="rounded-md bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-medium text-amber-800"
                >
                  {s}
                </span>
              ))
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <p className="text-xs font-semibold text-slate-900">Unverified / Missing evidence</p>
          <p className="text-[11px] text-slate-400 mb-2">
            Not explicitly mentioned in resume (not proven inability)
          </p>
          <div className="flex flex-wrap gap-1.5">
            {detail.missing_skills.length === 0 ? (
              <span className="text-xs text-slate-400">None</span>
            ) : (
              detail.missing_skills.map((s) => (
                <span
                  key={s}
                  className="rounded-md bg-slate-100 border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700"
                >
                  {s}
                </span>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Evidence Analysis Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Evidence analysis</h3>
          <p className="text-xs text-slate-500">
            Resume evidence mapped to job requirements — claims are not independently verified.
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-100 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                <th className="py-2.5 pr-3">Requirement</th>
                <th className="py-2.5 pr-3">Supporting Resume Excerpt</th>
                <th className="py-2.5 pr-3">Classification</th>
                <th className="py-2.5 pr-3">Match Explanation</th>
                <th className="py-2.5 text-right">Confidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {detail.evidences.map((ev) => (
                <tr key={ev.id} className="align-top">
                  <td className="py-3 pr-3 font-medium text-slate-900 min-w-[140px]">
                    {ev.requirement_text}
                  </td>
                  <td className="py-3 pr-3 text-slate-600 max-w-xs">
                    <p>&ldquo;{ev.resume_evidence_excerpt}&rdquo;</p>
                    {ev.distinction_note && (
                      <p className="mt-1 text-[11px] text-slate-400">{ev.distinction_note}</p>
                    )}
                  </td>
                  <td className="py-3 pr-3">
                    <StatusBadge label={ev.classification} />
                  </td>
                  <td className="py-3 pr-3 text-slate-600 max-w-xs">{ev.match_explanation}</td>
                  <td className="py-3 text-right">
                    <StatusBadge label={ev.confidence} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 3 Insight Cards: Strengths, Skill gaps, Uncertainties */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-semibold text-slate-900 flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
              Strengths
            </h4>
            <StatusBadge label="Direct" />
          </div>
          <ul className="space-y-1.5 text-xs text-slate-600">
            {detail.strengths.map((s, i) => (
              <li key={i}>• {s}</li>
            ))}
          </ul>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-semibold text-slate-900 flex items-center gap-1.5">
              <AlertCircle className="h-3.5 w-3.5 text-amber-600" />
              Skill gaps
            </h4>
            <StatusBadge label="Partial" />
          </div>
          <ul className="space-y-1.5 text-xs text-slate-600">
            {detail.skill_gaps.length === 0 ? (
              <li className="text-slate-400">No major gaps detected.</li>
            ) : (
              detail.skill_gaps.map((g, i) => <li key={i}>• {g}</li>)
            )}
          </ul>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-semibold text-slate-900 flex items-center gap-1.5">
              <HelpCircle className="h-3.5 w-3.5 text-red-600" />
              Uncertainties
            </h4>
            <StatusBadge label="Unclear" />
          </div>
          <ul className="space-y-1.5 text-xs text-slate-600">
            {detail.uncertainties.length === 0 ? (
              <li className="text-slate-400">No timeline or claim ambiguities flagged.</li>
            ) : (
              detail.uncertainties.map((u, i) => <li key={i}>• {u}</li>)
            )}
          </ul>
        </div>
      </div>

      {/* Experience & Project Evidence + AI Explanation */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900">
            Relevant experience &amp; project evidence
          </h3>
          {detail.relevant_experience_summary.map((exp, idx) => (
            <div key={idx} className="rounded-lg border border-slate-100 bg-[#F7F8FA] p-3 text-xs">
              <p className="font-semibold text-slate-900">
                {exp.role} · {exp.company}
              </p>
              <p className="text-[11px] text-slate-500">{exp.duration}</p>
              {exp.highlights?.slice(0, 2).map((h, i) => (
                <p key={i} className="mt-1 text-slate-600">
                  • {h}
                </p>
              ))}
            </div>
          ))}
          {detail.project_evidence_summary.map((proj, idx) => (
            <div key={idx} className="rounded-lg border border-slate-100 bg-blue-50/40 p-3 text-xs">
              <p className="font-semibold text-slate-900">Project: {proj.name}</p>
              <p className="mt-0.5 text-slate-600">{proj.summary}</p>
            </div>
          ))}
        </div>

        {/* Recruiter Recommendation & Human-in-the-loop Override */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
              <ShieldCheck className="h-4 w-4 text-[#2E5BFF]" />
              Recruiter recommendation &amp; human oversight
            </h3>
            <StatusBadge label={effectiveRec} />
          </div>

          <div className="rounded-lg bg-[#F7F8FA] p-3 text-xs text-slate-700 space-y-1.5">
            <p className="font-medium text-slate-900">System rationale</p>
            <p>{detail.recommendation_rationale}</p>
            <p className="pt-1 text-slate-500">{detail.ai_explanation}</p>
          </div>

          <div className="space-y-2 border-t border-slate-100 pt-3">
            <label className="block text-xs font-semibold text-slate-800">
              Final recruiter decision (human-in-the-loop)
            </label>
            <div className="flex flex-wrap gap-2">
              {["Shortlist", "Human Review", "Hold", "Reject"].map((opt) => (
                <button
                  key={opt}
                  type="button"
                  onClick={() => setOverrideDecision(opt)}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    overrideDecision === opt
                      ? "border-[#2E5BFF] bg-blue-50 text-[#2E5BFF]"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {opt}
                </button>
              ))}
            </div>
            <textarea
              rows={2}
              value={overrideNotes}
              onChange={(e) => setOverrideNotes(e.target.value)}
              placeholder="Optional recruiter rationale or calibration notes..."
              className="w-full rounded-lg border border-slate-200 p-2.5 text-xs focus:border-[#2E5BFF] focus:outline-none"
            />
            {savedBanner && <p className="text-xs text-emerald-700">{savedBanner}</p>}
            <div className="flex items-center justify-between pt-1">
              <span className="text-[11px] text-slate-400">
                AI-assisted signal only — recruiter judgment required.
              </span>
              <div className="flex gap-2">
                <button
                  onClick={handleSaveDecision}
                  disabled={savingOverride}
                  className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {savingOverride ? "Saving..." : "Save decision"}
                </button>
                <Link
                  to={`/interviews?evaluationId=${detail.id}`}
                  className="rounded-lg bg-[#2E5BFF] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#2246D8]"
                >
                  Open interview intelligence
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
