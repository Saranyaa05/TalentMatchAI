import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Database,
  FilePlus2,
  Sparkles,
  UploadCloud,
  UserCheck,
  AlertTriangle,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { extractErrorMessage, systemApi } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import { getTimeGreeting, useRecruiter } from "../context/RecruiterContext";
import type { DashboardData } from "../types";

export const OverviewPage: React.FC = () => {
  const navigate = useNavigate();
  const { recruiter } = useRecruiter();
  const firstName = (recruiter?.name || "Recruiter").trim().split(/\s+/)[0];
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);

  const fetchDashboard = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await systemApi.dashboard();
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboard();
  }, []);

  const handleLoadDemo = async () => {
    setSeeding(true);
    try {
      await systemApi.seedDemo();
      await fetchDashboard();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSeeding(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="h-12 w-72 rounded-lg bg-slate-200" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 rounded-xl bg-white border border-slate-200" />
          ))}
        </div>
        <div className="h-72 rounded-xl bg-white border border-slate-200" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
        <p className="font-semibold">Unable to load dashboard</p>
        <p className="mt-1">{error}</p>
        <button
          onClick={fetchDashboard}
          className="mt-3 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700"
        >
          Retry
        </button>
      </div>
    );
  }

  const kpis = data?.kpis;
  const isEmpty =
    (kpis?.total_jobs || 0) === 0 && (kpis?.total_candidates_evaluated || 0) === 0;

  return (
    <div className="space-y-6">
      {/* Header matching Figma 01 · Overview */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            {getTimeGreeting()}, {firstName}
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Here&apos;s what&apos;s happening across your hiring pipeline today.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {isEmpty && (
            <button
              onClick={handleLoadDemo}
              disabled={seeding}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-medium text-[#2E5BFF] hover:bg-indigo-100 disabled:opacity-50"
            >
              <Database className="h-3.5 w-3.5" />
              {seeding ? "Loading demo data..." : "Load optional demo data"}
            </button>
          )}
          <button
            onClick={() => navigate("/jobs")}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white shadow-sm hover:bg-[#2246D8]"
          >
            <FilePlus2 className="h-3.5 w-3.5" />
            New job
          </button>
          <button
            onClick={() => navigate("/resumes")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <UploadCloud className="h-3.5 w-3.5" />
            Upload resumes
          </button>
        </div>
      </div>

      {/* Empty State Banner when DB has 0 records */}
      {isEmpty && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-[#2E5BFF]">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Your database workspace is clean and ready
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Create your first job description and upload resumes to generate explainable
                evaluations—or load clearly labelled optional demonstration data to explore.
              </p>
            </div>
          </div>
          <Link
            to="/jobs"
            className="shrink-0 rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8]"
          >
            Create first job
          </Link>
        </div>
      )}

      {/* 4 KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Candidates evaluated</span>
            <UserCheck className="h-4 w-4 text-slate-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-2.5">
            <span className="text-2xl font-semibold text-slate-900 tabular-nums">
              {kpis?.total_candidates_evaluated ?? 0}
            </span>
            <span className="rounded bg-blue-50 px-1.5 py-0.5 text-[11px] font-medium text-[#2E5BFF]">
              Avg {kpis?.average_match_score ?? 0}/100
            </span>
          </div>
          <p className="mt-1.5 text-[11px] text-slate-400">Live PostgreSQL evaluation records</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Active job descriptions</span>
            <Briefcase className="h-4 w-4 text-slate-400" />
          </div>
          <div className="mt-3 flex items-baseline gap-2.5">
            <span className="text-2xl font-semibold text-slate-900 tabular-nums">
              {kpis?.active_jobs ?? 0}
            </span>
            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600">
              {kpis?.total_jobs ?? 0} total
            </span>
          </div>
          <p className="mt-1.5 text-[11px] text-slate-400">Structured &amp; active openings</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Shortlisted</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-3 flex items-baseline gap-2.5">
            <span className="text-2xl font-semibold text-slate-900 tabular-nums">
              {kpis?.shortlisted_candidates ?? 0}
            </span>
            <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[11px] font-medium text-emerald-700">
              Direct fit
            </span>
          </div>
          <p className="mt-1.5 text-[11px] text-slate-400">Strong evidence-backed matches</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500">Human review needed</span>
            <AlertTriangle className="h-4 w-4 text-amber-500" />
          </div>
          <div className="mt-3 flex items-baseline gap-2.5">
            <span className="text-2xl font-semibold text-slate-900 tabular-nums">
              {kpis?.human_review_candidates ?? 0}
            </span>
            {(kpis?.human_review_candidates ?? 0) > 0 && (
              <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-medium text-amber-800">
                Needs attention
              </span>
            )}
          </div>
          <p className="mt-1.5 text-[11px] text-slate-400">Ambiguous or partial evidence</p>
        </div>
      </div>

      {/* Middle Row: Trend Chart + Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8 rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Candidate evaluation trend &amp; outcome mix
              </h3>
              <p className="text-xs text-slate-500">
                Evaluations completed · last 14 days
              </p>
            </div>
            <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
              {kpis?.total_candidates_evaluated ?? 0} total screened
            </span>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="md:col-span-2 h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data?.evaluation_trend || []}>
                  <defs>
                    <linearGradient id="evalFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#2E5BFF" stopOpacity={0.18} />
                      <stop offset="95%" stopColor="#2E5BFF" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" vertical={false} />
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#94A3B8" }} axisLine={false} tickLine={false} width={28} />
                  <Tooltip
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #E2E8F0",
                      fontSize: "12px",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="evaluations"
                    stroke="#2E5BFF"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#evalFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <div className="h-56">
              <p className="mb-1 text-[11px] font-medium text-slate-500">Decision breakdown</p>
              <ResponsiveContainer width="100%" height="90%">
                <BarChart data={data?.recommendation_distribution || []} layout="vertical">
                  <XAxis type="number" allowDecimals={false} hide />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={86}
                    tick={{ fontSize: 11, fill: "#475569" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip contentStyle={{ borderRadius: "8px", fontSize: "12px" }} />
                  <Bar dataKey="value" fill="#2E5BFF" radius={[0, 4, 4, 0]} barSize={14} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div className="lg:col-span-4 rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Recent activity</h3>
            <Link to="/candidates" className="text-xs font-medium text-[#2E5BFF] hover:underline">
              View all →
            </Link>
          </div>
          <div className="mt-4 space-y-3">
            {(data?.recent_activity || []).length === 0 ? (
              <p className="py-8 text-center text-xs text-slate-400">
                Activity will appear here as you add jobs and evaluate resumes.
              </p>
            ) : (
              data?.recent_activity.slice(0, 5).map((act) => (
                <div key={act.id} className="flex items-start gap-3 rounded-lg p-2 hover:bg-slate-50">
                  <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-[#2E5BFF]" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <p className="truncate text-xs font-medium text-slate-900">{act.title}</p>
                      {act.is_demo && (
                        <span className="rounded bg-slate-100 px-1 py-0.5 text-[9px] font-medium text-slate-500">
                          DEMO
                        </span>
                      )}
                    </div>
                    <p className="truncate text-[11px] text-slate-500">{act.subtitle}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Bottom Row: Active Job Openings + Recently Evaluated */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Active job openings</h3>
            <Link to="/jobs" className="text-xs font-medium text-[#2E5BFF] hover:underline">
              All jobs →
            </Link>
          </div>
          <div className="mt-4 divide-y divide-slate-100">
            {(data?.active_job_openings || []).length === 0 ? (
              <p className="py-8 text-center text-xs text-slate-400">
                No active jobs yet. Create a job description to begin.
              </p>
            ) : (
              data?.active_job_openings.map((job) => (
                <Link
                  key={job.id}
                  to={`/jobs?jobId=${job.id}`}
                  className="flex items-center justify-between py-3 hover:bg-slate-50/60 px-2 rounded-lg transition-colors"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="truncate text-xs font-semibold text-slate-900">{job.title}</p>
                      <StatusBadge label={job.analysis_status} />
                    </div>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      {job.department} · {job.location} · {job.employment_type}
                    </p>
                  </div>
                  <div className="text-right shrink-0 ml-3">
                    <p className="text-xs font-semibold text-slate-800">
                      {job.candidate_count} candidates
                    </p>
                  </div>
                </Link>
              ))
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Recently evaluated</h3>
            <Link to="/candidates" className="text-xs font-medium text-[#2E5BFF] hover:underline">
              View results →
            </Link>
          </div>
          <div className="mt-4 divide-y divide-slate-100">
            {(data?.recent_evaluations || []).length === 0 ? (
              <p className="py-8 text-center text-xs text-slate-400">
                No evaluations yet. Upload resumes to generate match scores.
              </p>
            ) : (
              data?.recent_evaluations.map((ev) => (
                <Link
                  key={ev.id}
                  to={`/evaluations/${ev.id}`}
                  className="flex items-center justify-between py-3 px-2 rounded-lg hover:bg-slate-50/70 transition-colors"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-xs font-semibold text-[#2E5BFF]">
                      {ev.candidate_name.slice(0, 2).toUpperCase()}
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold text-slate-900">
                        {ev.candidate_name}
                      </p>
                      <p className="truncate text-[11px] text-slate-500">{ev.job_title}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <span className="text-sm font-semibold text-slate-900 tabular-nums">
                      {ev.overall_score.toFixed(0)}{" "}
                      <span className="text-[11px] font-normal text-slate-400">/100</span>
                    </span>
                    <StatusBadge label={ev.recommendation} />
                    <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
                  </div>
                </Link>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
