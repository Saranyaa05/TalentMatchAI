import React, { useEffect, useState } from "react";
import { Download, Search } from "lucide-react";
import { evaluationsApi, extractErrorMessage, jobsApi, reportsApi } from "../api/client";
import { ScoreProgressBar } from "../components/ScoreProgressBar";
import { StatusBadge } from "../components/StatusBadge";
import type { EvaluationDetail, EvaluationSummary, Job } from "../types";

export const ReportsPage: React.FC = () => {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [evaluations, setEvaluations] = useState<EvaluationSummary[]>([]);
  const [selected, setSelected] = useState<EvaluationDetail | null>(null);
  const [search, setSearch] = useState("");
  const [recFilter, setRecFilter] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([jobsApi.list(), evaluationsApi.list()])
      .then(([jList, eList]) => {
        setJobs(jList);
        setEvaluations(eList);
        if (eList[0]) loadDetail(eList[0].id);
      })
      .catch((err) => setError(extractErrorMessage(err)));
  }, []);

  const loadDetail = async (id: string) => {
    try {
      const d = await evaluationsApi.get(id);
      setSelected(d);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const filtered = evaluations.filter((e) => {
    const rec = e.recruiter_override_decision || e.recommendation;
    const matchRec = !recFilter || rec === recFilter;
    const q = search.trim().toLowerCase();
    const matchQ =
      !q ||
      e.candidate_name.toLowerCase().includes(q) ||
      e.job_title.toLowerCase().includes(q) ||
      e.candidate_code.toLowerCase().includes(q);
    return matchRec && matchQ;
  });

  return (
    <div className="space-y-6">
      {/* Header matching Figma 07 · Evaluation reports */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            Evaluation reports
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Evidence-led evaluation PDFs and job comparison exports generated from real database records.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {jobs[0] && (
            <a
              href={reportsApi.comparisonPdfUrl(selected?.job_id || jobs[0].id)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" />
              Job Comparison PDF
            </a>
          )}
          {selected && (
            <a
              href={reportsApi.evaluationPdfUrl(selected.id)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8]"
            >
              <Download className="h-3.5 w-3.5" />
              Download selected PDF
            </a>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Previous evaluations list */}
        <div className="lg:col-span-5 rounded-xl border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Previous evaluations</h3>
            <span className="text-[11px] text-slate-400">{filtered.length} report(s)</span>
          </div>

          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search candidate or job..."
              className="h-9 w-full rounded-lg border border-slate-200 pl-8 pr-3 text-xs focus:border-[#2E5BFF] focus:outline-none"
            />
          </div>

          <select
            value={recFilter}
            onChange={(e) => setRecFilter(e.target.value)}
            className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-xs text-slate-700"
          >
            <option value="">Recommendation: Any</option>
            <option value="Shortlist">Shortlist</option>
            <option value="Human Review">Human Review</option>
            <option value="Hold">Hold</option>
            <option value="Reject">Reject</option>
          </select>

          <div className="space-y-2 max-h-[640px] overflow-y-auto pr-1">
            {filtered.length === 0 ? (
              <p className="py-10 text-center text-xs text-slate-400">
                No evaluation reports available yet.
              </p>
            ) : (
              filtered.map((ev) => {
                const isSelected = selected?.id === ev.id;
                const rec = ev.recruiter_override_decision || ev.recommendation;
                return (
                  <button
                    key={ev.id}
                    onClick={() => loadDetail(ev.id)}
                    className={`w-full rounded-xl border p-3.5 text-left transition-colors ${
                      isSelected
                        ? "border-[#2E5BFF] bg-blue-50/40"
                        : "border-slate-200 bg-white hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-xs font-semibold text-slate-900">
                          {ev.candidate_name} · {ev.candidate_code}
                        </p>
                        <p className="text-[11px] text-slate-500">{ev.job_title}</p>
                      </div>
                      <span className="text-sm font-bold text-slate-900 tabular-nums">
                        {ev.overall_score.toFixed(0)}
                        <span className="text-[10px] font-normal text-slate-400"> /100</span>
                      </span>
                    </div>
                    <div className="mt-2.5 flex items-center justify-between">
                      <StatusBadge label={rec} />
                      <span className="text-[11px] font-medium text-[#2E5BFF]">
                        Preview report →
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Right: Report Preview */}
        <div className="lg:col-span-7 rounded-xl border border-slate-200 bg-white p-6 space-y-5">
          {!selected ? (
            <div className="py-16 text-center text-xs text-slate-400">
              Select an evaluation from the left to preview and export its PDF report.
            </div>
          ) : (
            <>
              <div className="flex items-start justify-between border-b border-slate-100 pb-4">
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    Report preview
                  </p>
                  <h3 className="mt-1 text-xl font-semibold text-slate-900">
                    {selected.candidate_name}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {selected.candidate_code} · {selected.job_title}
                  </p>
                  <div className="mt-2">
                    <StatusBadge
                      label={selected.recruiter_override_decision || selected.recommendation}
                    />
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-3xl font-bold text-slate-900 tabular-nums">
                    {selected.overall_score.toFixed(0)}
                    <span className="text-xs font-normal text-slate-400"> /100 match</span>
                  </p>
                  <a
                    href={reportsApi.evaluationPdfUrl(selected.id)}
                    className="mt-2 inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download PDF
                  </a>
                </div>
              </div>

              <div className="space-y-1.5">
                <h4 className="text-xs font-semibold text-slate-900">Candidate summary</h4>
                <p className="text-xs text-slate-600 leading-relaxed">
                  {selected.extracted_profile?.summary || selected.ai_explanation}
                </p>
              </div>

              <div className="space-y-3">
                <h4 className="text-xs font-semibold text-slate-900">Category scores</h4>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {Object.entries(selected.dimension_scores || {}).map(([k, d]) => (
                    <ScoreProgressBar
                      key={k}
                      label={d.label}
                      score={d.score}
                      maxScore={d.max_score}
                    />
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <h4 className="text-xs font-semibold text-slate-900">
                    Evidence-backed strengths
                  </h4>
                  <ul className="space-y-1 text-xs text-slate-600">
                    {selected.strengths.map((s, i) => (
                      <li key={i}>• {s}</li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-1.5">
                  <h4 className="text-xs font-semibold text-slate-900">
                    Skill gaps &amp; uncertainties
                  </h4>
                  <ul className="space-y-1 text-xs text-slate-600">
                    {[...selected.skill_gaps, ...selected.uncertainties]
                      .slice(0, 5)
                      .map((g, i) => (
                        <li key={i}>• {g}</li>
                      ))}
                  </ul>
                </div>
              </div>

              <div className="space-y-1.5 rounded-lg bg-[#F7F8FA] p-3.5">
                <h4 className="text-xs font-semibold text-slate-900">Recommendation rationale</h4>
                <p className="text-xs text-slate-600">{selected.recommendation_rationale}</p>
              </div>

              <div className="space-y-1.5">
                <h4 className="text-xs font-semibold text-slate-900">
                  Suggested interview questions
                </h4>
                <ol className="space-y-1 text-xs text-slate-600">
                  {selected.interview_questions.slice(0, 3).map((q, i) => (
                    <li key={q.id}>
                      <span className="font-semibold text-[#2E5BFF]">0{i + 1}</span> {q.question}
                    </li>
                  ))}
                </ol>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
