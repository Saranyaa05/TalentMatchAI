import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Database, RefreshCw, Shield, Trash2, XCircle } from "lucide-react";
import { extractErrorMessage, systemApi } from "../api/client";
import type { HealthStatus } from "../types";

export const SettingsPage: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const checkHealth = async () => {
    setLoading(true);
    setError(null);
    try {
      const h = await systemApi.health();
      setHealth(h);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    checkHealth();
  }, []);

  const handleSeedDemo = async () => {
    setBusy(true);
    setMessage(null);
    setError(null);
    try {
      const res = await systemApi.seedDemo();
      setMessage(
        res.already_seeded
          ? "Optional demonstration data is already loaded."
          : `Loaded ${res.jobs_created} demo jobs and ${res.evaluations_created} demo evaluations.`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleClearDemo = async () => {
    setBusy(true);
    setMessage(null);
    setError(null);
    try {
      const res = await systemApi.clearDemo();
      setMessage(
        `Removed demo records (${res.jobs_deleted} jobs, ${res.evaluations_deleted} evaluations). Real records preserved.`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            System settings &amp; diagnostics
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Inspect Neon PostgreSQL connectivity, provider-independent AI settings, and fairness controls.
          </p>
        </div>
        <button
          onClick={checkHealth}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh status
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-800">
          {message}
        </div>
      )}

      {/* Database & AI Cards */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Database className="h-4 w-4 text-[#2E5BFF]" />
              PostgreSQL Database
            </h3>
            {health?.database.connected ? (
              <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                <CheckCircle2 className="h-4 w-4" /> Connected
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs font-medium text-red-600">
                <XCircle className="h-4 w-4" /> Disconnected
              </span>
            )}
          </div>
          <div className="space-y-1.5 text-xs text-slate-600">
            <p>
              <span className="font-medium text-slate-800">Dialect:</span>{" "}
              {health?.database.dialect || "Unknown"}
            </p>
            <p>
              <span className="font-medium text-slate-800">Latency:</span>{" "}
              {health?.database.latency_ms ?? "-"} ms
            </p>
            {health?.database.version && (
              <p className="truncate">
                <span className="font-medium text-slate-800">Version:</span>{" "}
                {health.database.version}
              </p>
            )}
            <p className="pt-1 text-[11px] text-slate-400">
              Configured server-side via <code className="bg-slate-100 px-1 rounded">DATABASE_URL</code>{" "}
              (Neon PostgreSQL free tier supported).
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Cpu className="h-4 w-4 text-[#2E5BFF]" />
              AI Provider Layer
            </h3>
            <span className="rounded-md bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-[#2E5BFF]">
              {health?.ai.mode === "live" ? "LIVE MODE" : "MOCK MODE"}
            </span>
          </div>
          <div className="space-y-1.5 text-xs text-slate-600">
            <p>
              <span className="font-medium text-slate-800">Provider adapter:</span>{" "}
              {health?.ai.provider || "mock"}
            </p>
            <p>
              <span className="font-medium text-slate-800">Model:</span>{" "}
              {health?.ai.model || "deterministic-mock-v1"}
            </p>
            <p>
              <span className="font-medium text-slate-800">API key configured:</span>{" "}
              {health?.ai.api_key_configured ? "Yes (hidden server-side)" : "Not set"}
            </p>
            <p className="pt-1 text-[11px] text-slate-400">
              API credentials live strictly in backend <code className="bg-slate-100 px-1 rounded">.env</code>{" "}
              and are never sent to the browser.
            </p>
          </div>
        </div>
      </div>

      {/* Optional Demo Data Controls */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
        <h3 className="text-sm font-semibold text-slate-900">
          Optional demonstration data
        </h3>
        <p className="text-xs text-slate-500">
          Seed clearly labelled sample roles and candidates through the live extraction &amp; scoring
          pipeline, or clear demo records without affecting your real evaluations.
        </p>
        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={handleSeedDemo}
            disabled={busy}
            className="rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8] disabled:opacity-50"
          >
            Load optional demo dataset
          </button>
          <button
            onClick={handleClearDemo}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear demo data only
          </button>
        </div>
      </div>

      {/* Fairness & Reliability Guardrails */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2.5">
        <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
          <Shield className="h-4 w-4 text-emerald-600" />
          Fairness, privacy &amp; scoring transparency
        </h3>
        <ul className="space-y-1.5 text-xs text-slate-600">
          <li>• Deterministic Python weighted rubric (30/25/15/15/10/5 = 100); the LLM never computes or overrides final scores.</li>
          <li>• Candidate names, contact info, photos, age, gender, religion, caste, and marital status are excluded from matching and scoring.</li>
          <li>• Ambiguous or incomplete resumes route automatically to <strong>Human Review</strong> rather than automated rejection.</li>
          <li>• Supporting excerpts distinguish missing resume evidence from proven lack of capability.</li>
        </ul>
      </div>
    </div>
  );
};
