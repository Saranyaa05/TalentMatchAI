import React from "react";
import { X } from "lucide-react";
import type { EvaluationDetail } from "../types";
import { StatusBadge } from "./StatusBadge";

interface CandidateComparisonModalProps {
  jobTitle: string;
  candidates: EvaluationDetail[];
  onClose: () => void;
  onOpenFullPage?: () => void;
}

const DIMENSION_ORDER = [
  { key: "must_have_skills", label: "Must-have skills", max: 30 },
  { key: "relevant_experience", label: "Relevant experience", max: 25 },
  { key: "domain_fit", label: "Domain / problem fit", max: 15 },
  { key: "evidence_of_impact", label: "Evidence of impact", max: 15 },
  { key: "nice_to_have_skills", label: "Nice-to-have skills", max: 10 },
  { key: "stability_constraints", label: "Stability / constraints", max: 5 },
];

export const CandidateComparisonModal: React.FC<CandidateComparisonModalProps> = ({
  jobTitle,
  candidates,
  onClose,
  onOpenFullPage,
}) => {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 overflow-y-auto">
      <div className="w-full max-w-4xl rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
        {/* Header matching Figma Candidate comparison overlay */}
        <div className="flex items-start justify-between border-b border-slate-100 pb-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#2E5BFF]">
              Candidate Comparison
            </p>
            <h2 className="mt-1 text-xl font-semibold text-slate-900">
              Side-by-side evaluation
            </h2>
            <p className="text-xs text-slate-500">
              Evidence-based comparison for {jobTitle}
            </p>
          </div>
          <div className="flex items-center gap-2">
            {onOpenFullPage && (
              <button
                onClick={onOpenFullPage}
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Open full view
              </button>
            )}
            <button
              onClick={onClose}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-50 hover:text-slate-900"
              aria-label="Close comparison"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Top Candidate Summary Cards */}
        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {candidates.map((cand) => (
            <div
              key={cand.id}
              className="rounded-xl border border-slate-200 bg-[#F7F8FA] p-4 flex items-center justify-between"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-slate-900">
                  {cand.candidate_name}
                </p>
                <p className="text-[11px] text-slate-500">
                  {cand.candidate_code} · {cand.job_title}
                </p>
                <div className="mt-2">
                  <StatusBadge label={cand.recruiter_override_decision || cand.recommendation} />
                </div>
              </div>
              <div className="text-right shrink-0 ml-3">
                <span className="text-2xl font-bold text-slate-900 tabular-nums">
                  {cand.overall_score.toFixed(0)}
                </span>
                <span className="text-xs text-slate-400"> /100</span>
              </div>
            </div>
          ))}
        </div>

        {/* Weighted Criteria Bars */}
        <div className="mt-6">
          <div className="grid grid-cols-12 items-center border-b border-slate-100 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            <div className="col-span-4">Weighted criteria</div>
            <div className="col-span-8 grid gap-3" style={{ gridTemplateColumns: `repeat(${candidates.length}, minmax(0, 1fr))` }}>
              {candidates.map((c) => (
                <div key={c.id} className="truncate">
                  {c.candidate_name.split(" ")[0].toUpperCase()}
                </div>
              ))}
            </div>
          </div>

          <div className="divide-y divide-slate-100">
            {DIMENSION_ORDER.map((dim) => (
              <div key={dim.key} className="grid grid-cols-12 items-center py-3">
                <div className="col-span-4 text-xs font-medium text-slate-700 pr-2">
                  {dim.label}
                </div>
                <div
                  className="col-span-8 grid gap-3"
                  style={{ gridTemplateColumns: `repeat(${candidates.length}, minmax(0, 1fr))` }}
                >
                  {candidates.map((c, idx) => {
                    const item = c.dimension_scores?.[dim.key];
                    const val = item?.score ?? 0;
                    const pct = Math.min(100, Math.round((val / dim.max) * 100));
                    return (
                      <div key={c.id} className="space-y-1">
                        <span
                          className={`text-xs font-semibold tabular-nums ${
                            idx === 0 ? "text-[#2E5BFF]" : "text-slate-700"
                          }`}
                        >
                          {val} / {dim.max}
                        </span>
                        <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              idx === 0 ? "bg-[#2E5BFF]" : "bg-slate-400"
                            }`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Signals to Explore */}
        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-[#F7F8FA] p-4 space-y-1.5">
            <p className="text-xs font-semibold text-slate-900">Signals to explore</p>
            {candidates.map((c) => (
              <p key={c.id} className="text-xs text-slate-600">
                <span className="font-medium text-slate-900">{c.candidate_name.split(" ")[0]}:</span>{" "}
                {c.skill_gaps[0] || c.strengths[0] || "Ready for targeted interview verification."}
              </p>
            ))}
          </div>
          <div className="rounded-xl border border-slate-200 bg-[#F7F8FA] p-4 flex items-center">
            <p className="text-xs text-slate-600 leading-relaxed">
              Use interview evidence and role-specific context. Scores summarize available resume
              evidence; they do not predict performance or replace human judgment.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
