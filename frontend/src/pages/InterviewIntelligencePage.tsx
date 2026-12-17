import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Check, Copy, RefreshCw, Star } from "lucide-react";
import { evaluationsApi, extractErrorMessage, reportsApi } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import { useRecruiter } from "../context/RecruiterContext";
import type { EvaluationDetail, EvaluationSummary } from "../types";

const TABS = [
  { key: "ALL", label: "All questions" },
  { key: "TECHNICAL", label: "Technical" },
  { key: "PROJECT VERIFICATION", label: "Project verification" },
  { key: "MISSING SKILL", label: "Missing skills" },
  { key: "UNCLEAR CLAIM", label: "Unclear claims" },
];

export const InterviewIntelligencePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const { recruiter } = useRecruiter();
  const [evaluations, setEvaluations] = useState<EvaluationSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [detail, setDetail] = useState<EvaluationDetail | null>(null);
  const [activeTab, setActiveTab] = useState("ALL");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [noteInput, setNoteInput] = useState("");
  const [savingNote, setSavingNote] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    evaluationsApi
      .list()
      .then((list) => {
        setEvaluations(list);
        const paramId = searchParams.get("evaluationId");
        const target = paramId || list[0]?.id || "";
        if (target) loadDetail(target);
      })
      .catch((err) => setError(extractErrorMessage(err)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadDetail = async (id: string) => {
    setSelectedId(id);
    try {
      const d = await evaluationsApi.get(id);
      setDetail(d);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard?.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  const handleCopyAll = () => {
    if (!detail) return;
    const text = detail.interview_questions
      .map(
        (q, i) =>
          `${i + 1}. [${q.category}] ${q.question}\n   Reason: ${q.reason_for_asking}\n   Strong answer: ${q.strong_answer_indicators}`
      )
      .join("\n\n");
    handleCopy("ALL", text);
  };

  const handleToggleStar = async (questionId: string, current: boolean) => {
    if (!detail) return;
    const updated = await evaluationsApi.toggleStarQuestion(questionId, !current);
    setDetail({
      ...detail,
      interview_questions: detail.interview_questions.map((q) =>
        q.id === questionId ? updated : q
      ),
    });
  };

  const handleRegenerate = async () => {
    if (!detail) return;
    setRegenerating(true);
    try {
      const qs = await evaluationsApi.regenerateQuestions(detail.id);
      setDetail({ ...detail, interview_questions: qs });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setRegenerating(false);
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || !noteInput.trim()) return;
    setSavingNote(true);
    try {
      const note = await evaluationsApi.addNote(detail.id, recruiter?.name || "Recruiter", noteInput);
      setDetail({
        ...detail,
        interview_notes: [note, ...detail.interview_notes],
      });
      setNoteInput("");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSavingNote(false);
    }
  };

  const visibleQuestions =
    detail?.interview_questions.filter(
      (q) => activeTab === "ALL" || q.category === activeTab
    ) || [];

  return (
    <div className="space-y-6">
      {/* Header matching Figma 06 · Interview intelligence */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            Interview intelligence
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Turn evidence gaps and resume claims into focused, fair interview conversations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={selectedId}
            onChange={(e) => loadDetail(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-800"
          >
            {evaluations.map((e) => (
              <option key={e.id} value={e.id}>
                {e.candidate_name} · {e.job_title} ({e.overall_score.toFixed(0)}/100)
              </option>
            ))}
          </select>
          {detail && (
            <>
              <button
                onClick={handleCopyAll}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                {copiedId === "ALL" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedId === "ALL" ? "Copied" : "Copy all questions"}
              </button>
              <a
                href={reportsApi.evaluationPdfUrl(detail.id)}
                className="rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8]"
              >
                Export guide PDF
              </a>
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          {error}
        </div>
      )}

      {!detail ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-400">
          Evaluate at least one candidate to generate targeted interview questions.
        </div>
      ) : (
        <>
          {/* Candidate Strip */}
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white px-5 py-3.5">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-indigo-50 text-xs font-semibold text-[#2E5BFF]">
                {detail.candidate_name.slice(0, 2).toUpperCase()}
              </div>
              <div>
                <p className="text-sm font-semibold text-slate-900">
                  {detail.candidate_name} · {detail.candidate_code}
                </p>
                <p className="text-[11px] text-slate-500">{detail.job_title}</p>
              </div>
            </div>
            <div className="flex items-center gap-4 text-xs">
              <StatusBadge label={detail.recruiter_override_decision || detail.recommendation} />
              <span className="font-semibold text-slate-800">
                {detail.overall_score.toFixed(0)} match score
              </span>
              <span className="font-semibold text-[#2E5BFF]">
                {detail.confidence_score}% confidence
              </span>
              <button
                onClick={handleRegenerate}
                disabled={regenerating}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className={`h-3 w-3 ${regenerating ? "animate-spin" : ""}`} />
                Regenerate
              </button>
            </div>
          </div>

          {/* Category Tabs */}
          <div className="flex flex-wrap items-center gap-2">
            {TABS.map((t) => {
              const count =
                t.key === "ALL"
                  ? detail.interview_questions.length
                  : detail.interview_questions.filter((q) => q.category === t.key).length;
              return (
                <button
                  key={t.key}
                  onClick={() => setActiveTab(t.key)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                    activeTab === t.key
                      ? "bg-blue-50 text-[#2E5BFF] border border-blue-200"
                      : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  {t.label} <span className="ml-1 opacity-75">{String(count).padStart(2, "0")}</span>
                </button>
              );
            })}
          </div>

          {/* Paired Question + Strong Answer Indicator Cards */}
          <div className="space-y-3">
            {visibleQuestions.map((q, idx) => (
              <div key={q.id} className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                <div className="lg:col-span-7 rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <StatusBadge label={q.category} />
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleToggleStar(q.id, q.is_starred)}
                        className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-medium ${
                          q.is_starred
                            ? "bg-amber-50 text-amber-700"
                            : "text-slate-400 hover:text-slate-700"
                        }`}
                      >
                        <Star className={`h-3 w-3 ${q.is_starred ? "fill-amber-400" : ""}`} />
                        {q.is_starred ? "Priority" : "Review"}
                      </button>
                      <button
                        onClick={() => handleCopy(q.id, q.question)}
                        className="rounded border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
                      >
                        {copiedId === q.id ? "Copied" : "Copy"}
                      </button>
                    </div>
                  </div>
                  <p className="text-sm font-medium text-slate-900 leading-snug">{q.question}</p>
                  <p className="text-[11px] text-slate-500">
                    <span className="font-medium text-slate-700">Reason:</span> {q.reason_for_asking}
                  </p>
                  <p className="text-[11px] text-slate-400">
                    Related requirement: {q.related_requirement}
                  </p>
                </div>

                <div className="lg:col-span-5 rounded-xl border border-slate-200 bg-white p-4 flex flex-col justify-between">
                  <div>
                    <p className="text-xs font-semibold text-slate-900">Strong answer indicators</p>
                    <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">
                      {q.strong_answer_indicators}
                    </p>
                  </div>
                  <p className="mt-3 text-right text-[11px] font-medium text-slate-400">
                    {String(idx + 1).padStart(2, "0")}
                  </p>
                </div>
              </div>
            ))}
          </div>

          {/* Recruiter Interview Notes */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900">Recruiter interview notes</h3>
              <span className="text-[11px] text-slate-400">
                {detail.interview_notes.length} note(s) persisted
              </span>
            </div>
            <form onSubmit={handleAddNote} className="flex flex-col sm:flex-row gap-2.5">
              <textarea
                rows={2}
                value={noteInput}
                onChange={(e) => setNoteInput(e.target.value)}
                placeholder="Add context for the interview panel, follow-up observations, or handoff notes..."
                className="flex-1 rounded-lg border border-slate-200 p-2.5 text-xs focus:border-[#2E5BFF] focus:outline-none"
              />
              <button
                type="submit"
                disabled={savingNote || !noteInput.trim()}
                className="self-end sm:self-stretch rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8] disabled:opacity-50"
              >
                {savingNote ? "Saving..." : "Save note"}
              </button>
            </form>

            {detail.interview_notes.length > 0 && (
              <div className="space-y-2 pt-1">
                {detail.interview_notes.map((n) => (
                  <div key={n.id} className="rounded-lg border border-slate-100 bg-[#F7F8FA] p-3 text-xs">
                    <div className="flex items-center justify-between text-[11px] text-slate-400 mb-1">
                      <span className="font-medium text-slate-700">{n.author_name}</span>
                      <span>{new Date(n.created_at).toLocaleString()}</span>
                    </div>
                    <p className="text-slate-700">{n.content}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
