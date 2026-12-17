import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Download, GitCompare, Search } from "lucide-react";
import { evaluationsApi, extractErrorMessage, jobsApi, reportsApi } from "../api/client";
import { CandidateComparisonModal } from "../components/CandidateComparisonModal";
import { StatusBadge } from "../components/StatusBadge";
import type { EvaluationDetail, EvaluationSummary, Job } from "../types";

export const CandidatesPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [jobs, setJobs] = useState<Job[]>([]);
  const [evaluations, setEvaluations] = useState<EvaluationSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [jobId, setJobId] = useState(searchParams.get("jobId") || "");
  const [recommendation, setRecommendation] = useState("");
  const [scoreBand, setScoreBand] = useState("all");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  // Comparison Overlay
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareData, setCompareData] = useState<{
    job_title: string;
    candidates: EvaluationDetail[];
  } | null>(null);

  const fetchList = async () => {
    setLoading(true);
    setError(null);
    try {
      const minScore = scoreBand === "70-100" ? 70 : scoreBand === "50-69" ? 50 : undefined;
      const maxScore = scoreBand === "50-69" ? 69.9 : undefined;
      const [jobList, evalList] = await Promise.all([
        jobsApi.list(),
        evaluationsApi.list({
          job_id: jobId || undefined,
          recommendation: recommendation || undefined,
          min_score: minScore,
          max_score: maxScore,
          search: search || undefined,
        }),
      ]);
      setJobs(jobList);
      setEvaluations(evalList);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId, recommendation, scoreBand]);

  const handleOpenCompare = async () => {
    if (selectedIds.length < 2) return;
    setError(null);
    try {
      const res = await evaluationsApi.compare(selectedIds);
      setCompareData({ job_title: res.job_title, candidates: res.candidates });
      setCompareOpen(true);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const activeExportJobId = jobId || evaluations[0]?.job_id;

  return (
    <div className="space-y-5">
      {/* Header matching Figma 04 · Candidate results */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            Candidate results
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Ranked evidence-based evaluations · {evaluations.length} candidate(s)
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {activeExportJobId && (
            <a
              href={reportsApi.exportCsvUrl(activeExportJobId)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>
          )}
          <button
            onClick={handleOpenCompare}
            disabled={selectedIds.length < 2}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8] disabled:opacity-50"
          >
            <GitCompare className="h-3.5 w-3.5" />
            Compare selected · {selectedIds.length}
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            fetchList();
          }}
          className="relative flex-1 min-w-[200px]"
        >
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name or candidate ID"
            className="h-9 w-full rounded-lg border border-slate-200 pl-8 pr-3 text-xs focus:border-[#2E5BFF] focus:outline-none"
          />
        </form>

        <select
          value={jobId}
          onChange={(e) => setJobId(e.target.value)}
          className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs text-slate-700"
        >
          <option value="">All roles</option>
          {jobs.map((j) => (
            <option key={j.id} value={j.id}>
              {j.title}
            </option>
          ))}
        </select>

        <select
          value={recommendation}
          onChange={(e) => setRecommendation(e.target.value)}
          className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs text-slate-700"
        >
          <option value="">Any recommendation</option>
          <option value="Shortlist">Shortlist</option>
          <option value="Human Review">Human Review</option>
          <option value="Hold">Hold</option>
          <option value="Reject">Reject</option>
        </select>

        <select
          value={scoreBand}
          onChange={(e) => setScoreBand(e.target.value)}
          className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs text-slate-700"
        >
          <option value="all">All scores</option>
          <option value="70-100">70–100</option>
          <option value="50-69">50–69</option>
        </select>

        <button
          onClick={fetchList}
          className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          Apply
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          {error}
        </div>
      )}

      {/* Results Table */}
      <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-xs text-slate-400">Loading candidates...</div>
        ) : evaluations.length === 0 ? (
          <div className="p-10 text-center space-y-2">
            <p className="text-sm font-medium text-slate-700">No evaluated candidates match</p>
            <p className="text-xs text-slate-400">
              Upload resumes on the Resume Screening page to generate explainable scores.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/60 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3 pl-4 pr-2 w-8" />
                  <th className="py-3 px-3">Candidate</th>
                  <th className="py-3 px-3">Overall</th>
                  <th className="py-3 px-3">Must-Have</th>
                  <th className="py-3 px-3">Experience</th>
                  <th className="py-3 px-3">Domain Fit</th>
                  <th className="py-3 px-3">Recommendation</th>
                  <th className="py-3 px-4 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {evaluations.map((ev) => {
                  const checked = selectedIds.includes(ev.id);
                  const ds = ev.dimension_scores || {};
                  const effectiveRec = ev.recruiter_override_decision || ev.recommendation;
                  return (
                    <tr
                      key={ev.id}
                      className={`hover:bg-slate-50/70 transition-colors ${
                        checked ? "bg-blue-50/30" : ""
                      }`}
                    >
                      <td className="py-3.5 pl-4 pr-2">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleSelect(ev.id)}
                          className="rounded border-slate-300 text-[#2E5BFF]"
                        />
                      </td>
                      <td className="py-3.5 px-3">
                        <Link
                          to={`/evaluations/${ev.id}`}
                          className="flex items-center gap-3 group"
                        >
                          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-[11px] font-semibold text-[#2E5BFF]">
                            {ev.candidate_name.slice(0, 2).toUpperCase()}
                          </span>
                          <div>
                            <p className="font-semibold text-slate-900 group-hover:text-[#2E5BFF]">
                              {ev.candidate_name}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              {ev.candidate_code} · {ev.job_title}
                            </p>
                          </div>
                        </Link>
                      </td>
                      <td className="py-3.5 px-3 font-semibold text-slate-900 tabular-nums">
                        {ev.overall_score.toFixed(0)}{" "}
                        <span className="text-[11px] font-normal text-slate-400">/100</span>
                      </td>
                      <td className="py-3.5 px-3 text-slate-700 tabular-nums">
                        {ds.must_have_skills?.score ?? 0} / 30
                      </td>
                      <td className="py-3.5 px-3 text-slate-700 tabular-nums">
                        {ds.relevant_experience?.score ?? 0} / 25
                      </td>
                      <td className="py-3.5 px-3 text-slate-700 tabular-nums">
                        {ds.domain_fit?.score ?? 0} / 15
                      </td>
                      <td className="py-3.5 px-3">
                        <StatusBadge label={effectiveRec} />
                      </td>
                      <td className="py-3.5 px-4 text-right text-slate-600">
                        <Link
                          to={`/evaluations/${ev.id}`}
                          className="text-xs font-medium text-[#2E5BFF] hover:underline"
                        >
                          Inspect →
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {selectedIds.length > 0 && (
          <div className="flex items-center justify-between border-t border-slate-100 bg-blue-50/60 px-4 py-2.5 text-xs">
            <span className="font-medium text-[#2E5BFF]">
              {selectedIds.length} candidate(s) selected for side-by-side review
            </span>
            <button
              onClick={() => setSelectedIds([])}
              className="font-medium text-slate-600 hover:text-slate-900"
            >
              Clear selection
            </button>
          </div>
        )}
      </div>

      {compareOpen && compareData && (
        <CandidateComparisonModal
          jobTitle={compareData.job_title}
          candidates={compareData.candidates}
          onClose={() => setCompareOpen(false)}
          onOpenFullPage={() =>
            navigate(`/compare?ids=${encodeURIComponent(selectedIds.join(","))}`)
          }
        />
      )}
    </div>
  );
};
