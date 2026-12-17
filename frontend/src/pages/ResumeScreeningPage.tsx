import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  FileText,
  Play,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { evaluationsApi, extractErrorMessage, jobsApi, resumesApi } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { ExtractedResumeProfile, Job, ResumeItem } from "../types";

export const ResumeScreeningPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [selectedResumeIds, setSelectedResumeIds] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);
  const [evaluating, setEvaluating] = useState(false);
  const [pipelineStep, setPipelineStep] = useState<number>(0);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Paste tab
  const [mode, setMode] = useState<"upload" | "paste">("upload");
  const [pasteLabel, setPasteLabel] = useState("");
  const [pasteText, setPasteText] = useState("");

  // Extracted Profile Review Modal
  const [reviewingResume, setReviewingResume] = useState<ResumeItem | null>(null);
  const [editProfile, setEditProfile] = useState<ExtractedResumeProfile | null>(null);

  const loadJobsAndResumes = async (jobIdParam?: string) => {
    try {
      const jobList = await jobsApi.list();
      setJobs(jobList);
      const targetJob =
        jobIdParam || searchParams.get("jobId") || selectedJobId || jobList[0]?.id || "";
      setSelectedJobId(targetJob);
      if (targetJob) {
        const resList = await resumesApi.list(targetJob);
        setResumes(resList);
        setSelectedResumeIds(
          resList.filter((r) => r.parse_status === "EXTRACTED").map((r) => r.id)
        );
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  useEffect(() => {
    loadJobsAndResumes();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleJobChange = async (jobId: string) => {
    setSelectedJobId(jobId);
    setError(null);
    setBanner(null);
    const list = await resumesApi.list(jobId);
    setResumes(list);
    setSelectedResumeIds(list.filter((r) => r.parse_status === "EXTRACTED").map((r) => r.id));
  };

  const handleFilesSelected = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    if (!selectedJobId) {
      setError("Please select or create a job first.");
      return;
    }
    setUploading(true);
    setPipelineStep(1);
    setError(null);
    setBanner(null);
    try {
      setPipelineStep(2);
      const uploaded = await resumesApi.upload(selectedJobId, Array.from(files));
      const list = await resumesApi.list(selectedJobId);
      setResumes(list);
      const validNew = uploaded.filter((r) => r.parse_status === "EXTRACTED").map((r) => r.id);
      setSelectedResumeIds((prev) => Array.from(new Set([...prev, ...validNew])));
      const failedCount = uploaded.filter((r) => r.parse_status === "FAILED").length;
      setBanner(
        `Processed ${uploaded.length} file(s): ${validNew.length} extracted, ${failedCount} failed.`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const handlePasteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedJobId) {
      setError("Select a target job before pasting a resume.");
      return;
    }
    setUploading(true);
    setError(null);
    try {
      const created = await resumesApi.paste({
        job_id: selectedJobId,
        candidate_label: pasteLabel || undefined,
        raw_text: pasteText,
      });
      setPasteLabel("");
      setPasteText("");
      const list = await resumesApi.list(selectedJobId);
      setResumes(list);
      setSelectedResumeIds((prev) => Array.from(new Set([...prev, created.id])));
      setBanner(`Extracted profile for ${created.candidate_name || created.file_name}.`);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteResume = async (resumeId: string) => {
    await resumesApi.remove(resumeId);
    setResumes((prev) => prev.filter((r) => r.id !== resumeId));
    setSelectedResumeIds((prev) => prev.filter((id) => id !== resumeId));
  };

  const handleStartEvaluation = async () => {
    if (!selectedJobId || selectedResumeIds.length === 0) {
      setError("Select at least one valid extracted resume to evaluate.");
      return;
    }
    setEvaluating(true);
    setPipelineStep(3);
    setError(null);
    try {
      setPipelineStep(4);
      const created = await evaluationsApi.run(selectedJobId, selectedResumeIds);
      setBanner(`Completed ${created.length} explainable candidate evaluation(s).`);
      if (created.length === 1) {
        navigate(`/evaluations/${created[0].id}`);
      } else {
        navigate(`/candidates?jobId=${selectedJobId}`);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setEvaluating(false);
    }
  };

  const openProfileReview = (resume: ResumeItem) => {
    setReviewingResume(resume);
    const p = resume.extracted_profile;
    setEditProfile({
      full_name: p.full_name || resume.candidate_name || "Candidate",
      email: p.email ?? null,
      phone: p.phone ?? null,
      location: p.location ?? null,
      availability: p.availability ?? null,
      summary: p.summary || "",
      years_of_experience: p.years_of_experience || 0,
      professional_experience: p.professional_experience || [],
      technical_and_domain_skills: p.technical_and_domain_skills || [],
      projects: p.projects || [],
      education: p.education || [],
      certifications: p.certifications || [],
      achievements: p.achievements || [],
      employment_timeline: p.employment_timeline || [],
      measurable_accomplishments: p.measurable_accomplishments || [],
      extraction_warnings: p.extraction_warnings || [],
    });
  };

  const saveProfileReview = async () => {
    if (!reviewingResume || !editProfile) return;
    try {
      const updated = await resumesApi.updateProfile(reviewingResume.id, {
        full_name: editProfile.full_name,
        email: editProfile.email,
        location: editProfile.location,
        availability: editProfile.availability,
        extracted_profile: editProfile,
        profile_reviewed: true,
      });
      setResumes((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      setReviewingResume(null);
      setBanner("Extracted candidate profile reviewed and saved.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const selectedJob = jobs.find((j) => j.id === selectedJobId);
  const failedResumes = resumes.filter((r) => r.parse_status === "FAILED");
  const validResumes = resumes.filter((r) => r.parse_status === "EXTRACTED");

  return (
    <div className="space-y-6">
      {/* Header matching Figma 03 · Resume upload */}
      <div>
        <h2 className="text-2xl font-semibold tracking-tight text-slate-900">Screen resumes</h2>
        <p className="mt-1 text-xs text-slate-500">
          Add candidate files or pasted resume text and evaluate them against an active role.
        </p>
      </div>

      {/* Role Selector Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-3.5">
        <div className="flex items-center gap-3 flex-1">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Evaluating for
          </span>
          <select
            value={selectedJobId}
            onChange={(e) => handleJobChange(e.target.value)}
            className="flex-1 max-w-md rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
          >
            {jobs.length === 0 && <option value="">No jobs found — create a job first</option>}
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>
                {j.title} ({j.department})
              </option>
            ))}
          </select>
        </div>
        {selectedJob && (
          <span className="rounded-md bg-blue-50 px-2.5 py-1 text-[11px] font-medium text-[#2E5BFF]">
            {selectedJob.candidate_count} candidates already evaluated
          </span>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          {error}
        </div>
      )}
      {banner && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-800">
          {banner}
        </div>
      )}

      {/* Mode Switch & Dropzone */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
          <button
            onClick={() => setMode("upload")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
              mode === "upload"
                ? "bg-[#2E5BFF] text-white"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            Upload PDF / DOCX files
          </button>
          <button
            onClick={() => setMode("paste")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
              mode === "paste"
                ? "bg-[#2E5BFF] text-white"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            Paste resume text
          </button>
        </div>

        {mode === "upload" ? (
          <label
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFilesSelected(e.dataTransfer.files);
            }}
            className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-[#F7F8FA] px-6 py-10 text-center hover:border-[#2E5BFF] hover:bg-blue-50/30 transition-colors"
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-[#2E5BFF]">
              <UploadCloud className="h-5 w-5" />
            </div>
            <p className="mt-3 text-sm font-semibold text-slate-900">
              {uploading ? "Extracting documents..." : "Drop resumes here or browse files"}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Upload multiple PDF or DOCX files · 20 MB max per file
            </p>
            <input
              type="file"
              multiple
              accept=".pdf,.docx"
              onChange={(e) => handleFilesSelected(e.target.files)}
              className="hidden"
            />
          </label>
        ) : (
          <form onSubmit={handlePasteSubmit} className="space-y-3">
            <input
              type="text"
              value={pasteLabel}
              onChange={(e) => setPasteLabel(e.target.value)}
              placeholder="Optional file label (e.g. candidate_name_cv)"
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs focus:border-[#2E5BFF] focus:outline-none"
            />
            <textarea
              rows={7}
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              placeholder="Paste full candidate resume text (experience, skills, projects, education)..."
              className="w-full rounded-lg border border-slate-200 p-3 text-xs focus:border-[#2E5BFF] focus:outline-none"
            />
            <button
              type="submit"
              disabled={uploading || pasteText.trim().length < 40}
              className="rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8] disabled:opacity-50"
            >
              {uploading ? "Extracting..." : "Extract pasted resume"}
            </button>
          </form>
        )}
      </div>

      {/* Bottom Split: Files to evaluate + Evaluation pipeline */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7 rounded-xl border border-slate-200 bg-white p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Files to evaluate</h3>
            <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-[#2E5BFF]">
              {resumes.length} file(s)
            </span>
          </div>

          {resumes.length === 0 ? (
            <p className="py-10 text-center text-xs text-slate-400">
              No resumes uploaded for this role yet.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-100 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    <th className="py-2 pr-2">Select</th>
                    <th className="py-2 pr-3">File / Candidate</th>
                    <th className="py-2 pr-3">Size</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {resumes.map((r) => {
                    const isValid = r.parse_status === "EXTRACTED";
                    const checked = selectedResumeIds.includes(r.id);
                    return (
                      <tr key={r.id} className="align-top">
                        <td className="py-3 pr-2">
                          <input
                            type="checkbox"
                            disabled={!isValid}
                            checked={checked}
                            onChange={(e) =>
                              setSelectedResumeIds((prev) =>
                                e.target.checked
                                  ? [...prev, r.id]
                                  : prev.filter((id) => id !== r.id)
                              )
                            }
                            className="rounded border-slate-300 text-[#2E5BFF]"
                          />
                        </td>
                        <td className="py-3 pr-3">
                          <div className="flex items-start gap-2">
                            <FileText className="h-4 w-4 shrink-0 text-slate-400 mt-0.5" />
                            <div>
                              <p className="font-medium text-slate-900">{r.file_name}</p>
                              <p className="text-[11px] text-slate-500">
                                {r.candidate_name
                                  ? `${r.candidate_name} · ${r.candidate_code}`
                                  : r.file_type.toUpperCase()}
                                {r.page_count ? ` · ${r.page_count} pages` : ""}
                              </p>
                              {r.error_message && (
                                <p className="mt-1 text-[11px] text-red-600">{r.error_message}</p>
                              )}
                            </div>
                          </div>
                        </td>
                        <td className="py-3 pr-3 text-slate-500 whitespace-nowrap">
                          {(r.file_size_bytes / 1024).toFixed(1)} KB
                        </td>
                        <td className="py-3 pr-3">
                          <StatusBadge label={r.parse_status} />
                        </td>
                        <td className="py-3 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-1.5">
                            {isValid && (
                              <button
                                onClick={() => openProfileReview(r)}
                                title="Review extracted profile"
                                className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                              >
                                <Eye className="h-3 w-3" />
                                Review
                              </button>
                            )}
                            <button
                              onClick={() => handleDeleteResume(r.id)}
                              title="Remove"
                              className="rounded p-1 text-slate-400 hover:text-red-600"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Right: Evaluation pipeline */}
        <div className="lg:col-span-5 space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Evaluation pipeline</h3>
              <p className="text-xs text-slate-500">
                Each valid profile is extracted and scored deterministically.
              </p>
            </div>

            <ol className="space-y-3 text-xs">
              {[
                { step: 1, title: "Text extraction", desc: "PyMuPDF / python-docx parsing" },
                { step: 2, title: "Profile extraction", desc: "Experience, projects, skills, timeline" },
                { step: 3, title: "Skill & evidence analysis", desc: "Direct, partial, missing, unclear mapping" },
                { step: 4, title: "Deterministic weighted scoring", desc: "Python 100-pt rubric & interview questions" },
              ].map((s) => {
                const done = pipelineStep >= s.step || validResumes.length > 0 && s.step <= 2;
                return (
                  <li key={s.step} className="flex items-start gap-3">
                    <span
                      className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold ${
                        done
                          ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                          : "bg-slate-100 text-slate-500"
                      }`}
                    >
                      {done ? "✓" : s.step}
                    </span>
                    <div>
                      <p className="font-medium text-slate-900">{s.title}</p>
                      <p className="text-[11px] text-slate-500">{s.desc}</p>
                    </div>
                  </li>
                );
              })}
            </ol>

            {failedResumes.length > 0 && (
              <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold">{failedResumes.length} file(s) failed parsing</p>
                  <p className="text-[11px]">
                    Unreadable or unsupported files are excluded and will never be silently scored.
                    Continue with {validResumes.length} valid resume(s).
                  </p>
                </div>
              </div>
            )}

            <button
              onClick={handleStartEvaluation}
              disabled={evaluating || selectedResumeIds.length === 0}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#2E5BFF] px-4 py-2.5 text-xs font-medium text-white hover:bg-[#2246D8] disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {evaluating
                ? "Running explainable matching..."
                : `Start evaluation (${selectedResumeIds.length} selected)`}
            </button>
          </div>
        </div>
      </div>

      {/* Extracted Profile Review Modal */}
      {reviewingResume && editProfile && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 overflow-y-auto">
          <div className="w-full max-w-2xl rounded-2xl border border-slate-200 bg-white p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Review extracted profile
                </h3>
                <p className="text-xs text-slate-500">
                  {reviewingResume.file_name} · Verify extracted data before matching
                </p>
              </div>
              <button
                onClick={() => setReviewingResume(null)}
                className="rounded-lg p-1 text-slate-400 hover:text-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {(editProfile.extraction_warnings || []).length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                {editProfile.extraction_warnings.map((w, i) => (
                  <p key={i}>• {w}</p>
                ))}
              </div>
            )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="text-xs font-medium text-slate-700">Full name</label>
                <input
                  value={editProfile.full_name}
                  onChange={(e) => setEditProfile({ ...editProfile, full_name: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Years of experience</label>
                <input
                  type="number"
                  value={editProfile.years_of_experience}
                  onChange={(e) =>
                    setEditProfile({
                      ...editProfile,
                      years_of_experience: Number(e.target.value) || 0,
                    })
                  }
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Location</label>
                <input
                  value={editProfile.location || ""}
                  onChange={(e) => setEditProfile({ ...editProfile, location: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Availability</label>
                <input
                  value={editProfile.availability || ""}
                  onChange={(e) =>
                    setEditProfile({ ...editProfile, availability: e.target.value })
                  }
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs"
                />
              </div>
            </div>

            <div>
              <label className="text-xs font-medium text-slate-700">
                Technical &amp; domain skills (comma-separated)
              </label>
              <input
                value={editProfile.technical_and_domain_skills.join(", ")}
                onChange={(e) =>
                  setEditProfile({
                    ...editProfile,
                    technical_and_domain_skills: e.target.value
                      .split(",")
                      .map((s) => s.trim())
                      .filter(Boolean),
                  })
                }
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs"
              />
            </div>

            <div>
              <label className="text-xs font-medium text-slate-700">
                Extracted experience ({editProfile.professional_experience.length} roles)
              </label>
              <div className="mt-1 max-h-40 overflow-y-auto space-y-2 rounded-lg border border-slate-200 p-2.5 bg-slate-50">
                {editProfile.professional_experience.length === 0 ? (
                  <p className="text-xs text-slate-400">No structured roles extracted.</p>
                ) : (
                  editProfile.professional_experience.map((exp, i) => (
                    <div key={i} className="text-xs">
                      <p className="font-semibold text-slate-800">
                        {exp.role} · {exp.company}{" "}
                        <span className="font-normal text-slate-500">({exp.duration})</span>
                      </p>
                      {exp.highlights.slice(0, 2).map((h, j) => (
                        <p key={j} className="text-[11px] text-slate-600">
                          • {h}
                        </p>
                      ))}
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setReviewingResume(null)}
                className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                onClick={saveProfileReview}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#2E5BFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#2246D8]"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Save reviewed profile
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
