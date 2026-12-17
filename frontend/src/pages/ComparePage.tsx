import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, GitCompare } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { evaluationsApi, extractErrorMessage, jobsApi, reportsApi } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { EvaluationDetail, EvaluationSummary, Job } from "../types";

const COLORS = ["#2E5BFF", "#10B981", "#F59E0B", "#6366F1"];

const DIMENSION_META = [
  { key: "must_have_skills", label: "Must-have skills", max: 30 },
  { key: "relevant_experience", label: "Relevant experience", max: 25 },
  { key: "domain_fit", label: "Domain / problem fit", max: 15 },
  { key: "evidence_of_impact", label: "Evidence of impact", max: 15 },
  { key: "nice_to_have_skills", label: "Nice-to-have skills", max: 10 },
  { key: "stability_constraints", label: "Stability / constraints", max: 5 },
];

export const ComparePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState("");
  const [jobEvaluations, setJobEvaluations] = useState<EvaluationSummary[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [compared, setCompared] = useState<EvaluationDetail[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const initialIds = (searchParams.get("ids") || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    jobsApi
      .list()
      .then(async (list) => {
        setJobs(list);
        if (initialIds.length >= 2) {
          const res = await evaluationsApi.compare(initialIds);
          setSelectedJobId(res.job_id);
          setCompared(res.candidates);
          setSelectedIds(initialIds);
          const allForJob = await evaluationsApi.list({ job_id: res.job_id });
          setJobEvaluations(allForJob);
        } else if (list[0]) {
          handleJobSelect(list[0].id);
        }
      })
      .catch((err) => setError(extractErrorMessage(err)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleJobSelect = async (jobId: string) => {
    setSelectedJobId(jobId);
    setError(null);
    const evals = await evaluationsApi.list({ job_id: jobId });
    setJobEvaluations(evals);
    const defaultPick = evals.slice(0, Math.min(3, evals.length)).map((e) => e.id);
    setSelectedIds(defaultPick);
    if (defaultPick.length >= 2) {
      const res = await evaluationsApi.compare(defaultPick);
      setCompared(res.candidates);
    } else {
      setCompared([]);
    }
  };

  const toggleCandidate = async (id: string) => {
    const next = selectedIds.includes(id)
      ? selectedIds.filter((x) => x !== id)
      : [...selectedIds, id].slice(0, 4);
    setSelectedIds(next);
    if (next.length >= 2) {
      try {
        const res = await evaluationsApi.compare(next);
        setCompared(res.candidates);
        setError(null);
      } catch (err) {
        setError(extractErrorMessage(err));
      }
    } else {
      setCompared([]);
    }
  };

  const chartData = DIMENSION_META.map((dim) => {
    const row: Record<string, string | number> = { dimension: dim.label.split(" ")[0] };
    compared.forEach((c) => {
      row[c.candidate_name] = c.dimension_scores?.[dim.key]?.percentage ?? 0;
    });
    return row;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            Candidate comparison
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Side-by-side evidence comparison across candidates applying for the same role.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <select
            value={selectedJobId}
            onChange={(e) => handleJobSelect(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-800"
          >
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>
                {j.title}
              </option>
            ))}
          </select>
          {selectedJobId && compared.length >= 1 && (
            <a
              href={reportsApi.comparisonPdfUrl(selectedJobId)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8]"
            >
              <Download className="h-3.5 w-3.5" />
              Comparison PDF
            </a>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          {error}
        </div>
      )}

      {/* Candidate Picker Pills */}
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <p className="mb-2 text-xs font-semibold text-slate-800">
          Select 2–4 candidates to compare
        </p>
        {jobEvaluations.length < 2 ? (
          <p className="text-xs text-slate-400">
            At least 2 evaluated candidates are required for this job to run side-by-side comparison.
          </p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {jobEvaluations.map((ev) => {
              const active = selectedIds.includes(ev.id);
              return (
                <button
                  key={ev.id}
                  onClick={() => toggleCandidate(ev.id)}
                  className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? "border-[#2E5BFF] bg-blue-50 text-[#2E5BFF]"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  <GitCompare className="h-3.5 w-3.5" />
                  <span>{ev.candidate_name}</span>
                  <span className="font-semibold">{ev.overall_score.toFixed(0)}/100</span>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {compared.length >= 2 && (
        <>
          {/* Visualization Chart */}
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h3 className="text-sm font-semibold text-slate-900">
              Dimension attainment (% of dimension weight)
            </h3>
            <div className="mt-4 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" vertical={false} />
                  <XAxis dataKey="dimension" tick={{ fontSize: 11, fill: "#64748B" }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748B" }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  {compared.map((c, idx) => (
                    <Bar
                      key={c.id}
                      dataKey={c.candidate_name}
                      fill={COLORS[idx % COLORS.length]}
                      radius={[4, 4, 0, 0]}
                    />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Comparison Table */}
          <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto p-5">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-100 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3 pr-4">Criterion</th>
                  {compared.map((c) => (
                    <th key={c.id} className="py-3 px-3 min-w-[180px]">
                      <div className="text-sm font-semibold normal-case text-slate-900">
                        {c.candidate_name}
                      </div>
                      <div className="text-[11px] font-normal text-slate-400">
                        {c.candidate_code}
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-800">Overall Match</td>
                  {compared.map((c) => (
                    <td key={c.id} className="py-3 px-3 text-base font-bold text-[#2E5BFF] tabular-nums">
                      {c.overall_score.toFixed(1)} / 100
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-800">Recommendation</td>
                  {compared.map((c) => (
                    <td key={c.id} className="py-3 px-3">
                      <StatusBadge label={c.recruiter_override_decision || c.recommendation} />
                    </td>
                  ))}
                </tr>
                {DIMENSION_META.map((dim) => (
                  <tr key={dim.key}>
                    <td className="py-3 pr-4 font-medium text-slate-700">{dim.label}</td>
                    {compared.map((c) => {
                      const val = c.dimension_scores?.[dim.key]?.score ?? 0;
                      return (
                        <td key={c.id} className="py-3 px-3 tabular-nums text-slate-800">
                          <span className="font-semibold">{val}</span> / {dim.max}
                        </td>
                      );
                    })}
                  </tr>
                ))}
                <tr>
                  <td className="py-3 pr-4 font-medium text-slate-700 align-top">
                    Matched must-have &amp; core skills
                  </td>
                  {compared.map((c) => (
                    <td key={c.id} className="py-3 px-3 align-top text-slate-600">
                      {c.matched_skills.join(", ") || "None"}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-medium text-slate-700 align-top">Important gaps</td>
                  {compared.map((c) => (
                    <td key={c.id} className="py-3 px-3 align-top text-slate-600">
                      {c.skill_gaps.slice(0, 3).join("; ") || "None flagged"}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
};
