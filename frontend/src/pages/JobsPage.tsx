import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  FileUp,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";
import { extractErrorMessage, jobsApi } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { Job, StructuredJobRequirements } from "../types";

const EMPTY_REQS: StructuredJobRequirements = {
  job_title: "",
  seniority_level: "",
  required_experience: "",
  required_years_min: 0,
  must_have_skills: [],
  nice_to_have_skills: [],
  education_requirements: "",
  responsibilities: [],
  domain_knowledge: [],
  important_constraints: [],
  completeness_warnings: [],
};

export const JobsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Form fields
  const [title, setTitle] = useState("");
  const [department, setDepartment] = useState("Product & Design");
  const [seniority, setSeniority] = useState("Senior - IC");
  const [employmentType, setEmploymentType] = useState("Full-time");
  const [location, setLocation] = useState("Remote");
  const [rawDescription, setRawDescription] = useState("");
  const [reqs, setReqs] = useState<StructuredJobRequirements>(EMPTY_REQS);
  const [analysisStatus, setAnalysisStatus] = useState<"DRAFT" | "ANALYSED">("DRAFT");
  const [requirementsReviewed, setRequirementsReviewed] = useState(false);

  const loadJobs = async (selectId?: string | null) => {
    setLoading(true);
    try {
      const list = await jobsApi.list();
      setJobs(list);
      const targetId = selectId || searchParams.get("jobId");
      if (targetId) {
        const match = list.find((j) => j.id === targetId);
        if (match) applyJobToForm(match);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const applyJobToForm = (job: Job) => {
    setSelectedJobId(job.id);
    setTitle(job.title);
    setDepartment(job.department);
    setSeniority(job.seniority_level);
    setEmploymentType(job.employment_type);
    setLocation(job.location);
    setRawDescription(job.raw_description);
    setAnalysisStatus(job.analysis_status);
    setRequirementsReviewed(job.requirements_reviewed);
    setReqs({ ...EMPTY_REQS, ...(job.structured_requirements || {}) });
    setError(null);
  };

  const resetForm = () => {
    setSelectedJobId(null);
    setTitle("");
    setDepartment("Engineering");
    setSeniority("Senior - IC");
    setEmploymentType("Full-time");
    setLocation("Remote");
    setRawDescription("");
    setReqs(EMPTY_REQS);
    setAnalysisStatus("DRAFT");
    setRequirementsReviewed(false);
    setError(null);
    setBanner(null);
  };

  const handleSaveJob = async (): Promise<Job | null> => {
    setError(null);
    setBanner(null);
    if (title.trim().length < 2 || rawDescription.trim().length < 30) {
      setError("Please enter a job title and at least 30 characters in the job description.");
      return null;
    }
    setSaving(true);
    try {
      let saved: Job;
      if (selectedJobId) {
        saved = await jobsApi.update(selectedJobId, {
          title,
          department,
          seniority_level: seniority,
          employment_type: employmentType,
          location,
          raw_description: rawDescription,
        });
        setBanner("Job details updated.");
      } else {
        saved = await jobsApi.create({
          title,
          department,
          seniority_level: seniority,
          employment_type: employmentType,
          location,
          raw_description: rawDescription,
        });
        setBanner("Job created. Click 'Analyse requirements' to extract structured criteria.");
      }
      await loadJobs(saved.id);
      applyJobToForm(saved);
      return saved;
    } catch (err) {
      setError(extractErrorMessage(err));
      return null;
    } finally {
      setSaving(false);
    }
  };

  const handleAnalyze = async () => {
    setError(null);
    setBanner(null);
    let targetId = selectedJobId;
    if (!targetId) {
      const created = await handleSaveJob();
      if (!created) return;
      targetId = created.id;
    }
    setAnalyzing(true);
    try {
      const updated = await jobsApi.analyze(targetId);
      applyJobToForm(updated);
      await loadJobs(updated.id);
      setBanner("Requirements extracted. Review and edit fields before confirming.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleConfirmRequirements = async () => {
    if (!selectedJobId) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await jobsApi.update(selectedJobId, {
        structured_requirements: reqs,
        requirements_reviewed: true,
      });
      applyJobToForm(updated);
      await loadJobs(updated.id);
      setBanner("Structured requirements reviewed & saved.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (jobId: string) => {
    setError(null);
    try {
      await jobsApi.remove(jobId);
      if (selectedJobId === jobId) resetForm();
      await loadJobs(null);
      setBanner("Job deleted.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleUploadJd = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    try {
      const parsed = await jobsApi.uploadJdFile(file);
      setRawDescription(parsed.raw_text);
      if (!title.trim()) {
        setTitle(parsed.file_name.replace(/\.(pdf|docx)$/i, "").replace(/[_-]+/g, " "));
      }
      setBanner(`Extracted text from ${parsed.file_name}.`);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      e.target.value = "";
    }
  };

  const splitCommaList = (val: string) =>
    val
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

  return (
    <div className="space-y-6">
      {/* Header matching Figma 02 · Job setup */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
              {selectedJobId ? "Edit job description" : "Create a job description"}
            </h2>
            <StatusBadge label={analysisStatus} />
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Add role context, then let TalentMatch extract structured requirements for review.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={resetForm}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Plus className="h-3.5 w-3.5" />
            New job
          </button>
          {selectedJobId && (
            <button
              onClick={() => navigate(`/resumes?jobId=${selectedJobId}`)}
              className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-[#2E5BFF] hover:bg-blue-50"
            >
              Screen resumes →
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}
      {banner && (
        <div className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{banner}</span>
        </div>
      )}

      {/* Existing Jobs Selector Strip */}
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <div className="mb-2.5 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-800">
            Existing jobs ({jobs.length})
          </span>
          {loading && <span className="text-[11px] text-slate-400">Refreshing...</span>}
        </div>
        {jobs.length === 0 ? (
          <p className="text-xs text-slate-400">
            No jobs saved yet. Fill out the form below to create one.
          </p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {jobs.map((j) => (
              <div
                key={j.id}
                className={`group flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs transition-colors ${
                  selectedJobId === j.id
                    ? "border-[#2E5BFF] bg-blue-50/70 text-[#2E5BFF]"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                <button
                  onClick={() => applyJobToForm(j)}
                  className="font-medium text-left"
                >
                  {j.title}
                </button>
                <StatusBadge label={j.analysis_status} />
                <button
                  onClick={() => handleDelete(j.id)}
                  title="Delete job"
                  className="text-slate-400 hover:text-red-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Main 2-column layout matching Figma 02 · Job setup */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Role Details + Job Description */}
        <div className="lg:col-span-7 space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Role details</h3>
              <p className="text-xs text-slate-500">Tell us where this role fits your team.</p>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Job title
                </label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Senior Product Designer"
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Department
                </label>
                <input
                  type="text"
                  value={department}
                  onChange={(e) => setDepartment(e.target.value)}
                  placeholder="e.g. Product & Design"
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Seniority level
                </label>
                <input
                  type="text"
                  value={seniority}
                  onChange={(e) => setSeniority(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Employment type
                </label>
                <select
                  value={employmentType}
                  onChange={(e) => setEmploymentType(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
                >
                  <option>Full-time</option>
                  <option>Contract</option>
                  <option>Part-time</option>
                  <option>Internship</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Location
                </label>
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Job description</h3>
                <p className="text-xs text-slate-500">
                  Paste a raw role description or upload an existing PDF / DOCX file.
                </p>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50">
                <FileUp className="h-3.5 w-3.5" />
                Upload JD
                <input
                  type="file"
                  accept=".pdf,.docx"
                  onChange={handleUploadJd}
                  className="hidden"
                />
              </label>
            </div>

            <textarea
              rows={12}
              value={rawDescription}
              onChange={(e) => setRawDescription(e.target.value)}
              placeholder="Paste responsibilities, required skills, years of experience, domain context, and constraints..."
              className="w-full rounded-lg border border-slate-200 p-3 text-xs leading-relaxed text-slate-800 focus:border-[#2E5BFF] focus:outline-none"
            />

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <span className="text-[11px] text-slate-400">
                PDF, DOCX or pasted text · minimum 30 characters
              </span>
              <button
                onClick={handleSaveJob}
                disabled={saving}
                className="rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50"
              >
                {saving ? "Saving..." : selectedJobId ? "Save changes" : "Save job draft"}
              </button>
            </div>
          </div>
        </div>

        {/* Right: Requirement Analysis & Editable Criteria */}
        <div className="lg:col-span-5">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Requirement analysis</h3>
                <p className="text-xs text-slate-500">
                  Review and edit extracted criteria before evaluating candidates.
                </p>
              </div>
              <StatusBadge label={analysisStatus} />
            </div>

            <button
              onClick={handleAnalyze}
              disabled={analyzing}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-[#2E5BFF] px-4 py-2.5 text-xs font-medium text-white hover:bg-[#2246D8] disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {analyzing ? "Analysing requirements..." : "Analyse requirements"}
            </button>

            {(reqs.completeness_warnings || []).length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-[11px] text-amber-800 space-y-1">
                <p className="font-semibold">Completeness notes</p>
                {reqs.completeness_warnings.map((w, idx) => (
                  <p key={idx}>• {w}</p>
                ))}
              </div>
            )}

            <div className="space-y-3">
              <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-slate-800">Must-have skills</label>
                  <StatusBadge label="REQUIRED" />
                </div>
                <input
                  type="text"
                  value={(reqs.must_have_skills || []).join(", ")}
                  onChange={(e) =>
                    setReqs({ ...reqs, must_have_skills: splitCommaList(e.target.value) })
                  }
                  placeholder="Comma-separated skills (e.g. Figma, Python, PostgreSQL)"
                  className="w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>

              <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-slate-800">Nice-to-have skills</label>
                  <StatusBadge label="PREFERRED" />
                </div>
                <input
                  type="text"
                  value={(reqs.nice_to_have_skills || []).join(", ")}
                  onChange={(e) =>
                    setReqs({ ...reqs, nice_to_have_skills: splitCommaList(e.target.value) })
                  }
                  placeholder="Comma-separated preferred skills"
                  className="w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
                  <label className="text-xs font-semibold text-slate-800">Min years exp</label>
                  <input
                    type="number"
                    min={0}
                    max={40}
                    value={reqs.required_years_min ?? 0}
                    onChange={(e) =>
                      setReqs({
                        ...reqs,
                        required_years_min: Number(e.target.value) || 0,
                        required_experience: `${Number(e.target.value) || 0}+ years`,
                      })
                    }
                    className="w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#2E5BFF] focus:outline-none"
                  />
                </div>
                <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
                  <label className="text-xs font-semibold text-slate-800">Education</label>
                  <input
                    type="text"
                    value={reqs.education_requirements || ""}
                    onChange={(e) =>
                      setReqs({ ...reqs, education_requirements: e.target.value })
                    }
                    className="w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#2E5BFF] focus:outline-none"
                  />
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
                <label className="text-xs font-semibold text-slate-800">Domain knowledge</label>
                <input
                  type="text"
                  value={(reqs.domain_knowledge || []).join(", ")}
                  onChange={(e) =>
                    setReqs({ ...reqs, domain_knowledge: splitCommaList(e.target.value) })
                  }
                  className="w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>

              <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
                <label className="text-xs font-semibold text-slate-800">
                  Responsibilities (one per line)
                </label>
                <textarea
                  rows={3}
                  value={(reqs.responsibilities || []).join("\n")}
                  onChange={(e) =>
                    setReqs({
                      ...reqs,
                      responsibilities: e.target.value
                        .split("\n")
                        .map((s) => s.trim())
                        .filter(Boolean),
                    })
                  }
                  className="w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>

              <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
                <label className="text-xs font-semibold text-slate-800">Important constraints</label>
                <input
                  type="text"
                  value={(reqs.important_constraints || []).join(", ")}
                  onChange={(e) =>
                    setReqs({ ...reqs, important_constraints: splitCommaList(e.target.value) })
                  }
                  placeholder="Location, authorization, shift, travel constraints"
                  className="w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#2E5BFF] focus:outline-none"
                />
              </div>
            </div>

            {selectedJobId && (
              <button
                onClick={handleConfirmRequirements}
                disabled={saving}
                className={`w-full rounded-lg px-4 py-2 text-xs font-medium border transition-colors ${
                  requirementsReviewed
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                    : "border-slate-300 bg-slate-900 text-white hover:bg-slate-800"
                }`}
              >
                {requirementsReviewed
                  ? "✓ Requirements reviewed & saved (click to update)"
                  : "Confirm reviewed requirements"}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
