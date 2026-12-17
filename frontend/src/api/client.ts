import axios from "axios";
import type {
  DashboardData,
  EvaluationDetail,
  EvaluationSummary,
  ExtractedResumeProfile,
  HealthStatus,
  InterviewNote,
  InterviewQuestion,
  Job,
  ResumeItem,
  StructuredJobRequirements,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 60000,
});

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
    return err.message || "Request failed";
  }
  if (err instanceof Error) return err.message;
  return "Unexpected error occurred";
}

export const systemApi = {
  health: () => api.get<HealthStatus>("/api/health").then((r) => r.data),
  dashboard: () => api.get<DashboardData>("/api/dashboard").then((r) => r.data),
  seedDemo: () => api.post("/api/demo/seed").then((r) => r.data),
  clearDemo: () => api.delete("/api/demo/clear").then((r) => r.data),
};

export const jobsApi = {
  list: () => api.get<Job[]>("/api/jobs").then((r) => r.data),
  get: (id: string) => api.get<Job>(`/api/jobs/${id}`).then((r) => r.data),
  create: (payload: {
    title: string;
    department: string;
    seniority_level: string;
    employment_type: string;
    location: string;
    raw_description: string;
  }) => api.post<Job>("/api/jobs", payload).then((r) => r.data),
  uploadJdFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api
      .post<{ file_name: string; file_type: string; raw_text: string }>("/api/jobs/upload-jd", form)
      .then((r) => r.data);
  },
  update: (
    id: string,
    payload: Partial<{
      title: string;
      department: string;
      seniority_level: string;
      employment_type: string;
      location: string;
      raw_description: string;
      status: "ACTIVE" | "ARCHIVED" | "CLOSED";
      structured_requirements: StructuredJobRequirements;
      requirements_reviewed: boolean;
    }>
  ) => api.put<Job>(`/api/jobs/${id}`, payload).then((r) => r.data),
  analyze: (id: string) => api.post<Job>(`/api/jobs/${id}/analyze`).then((r) => r.data),
  remove: (id: string) => api.delete(`/api/jobs/${id}`),
};

export const resumesApi = {
  list: (jobId?: string) =>
    api
      .get<ResumeItem[]>("/api/resumes", { params: jobId ? { job_id: jobId } : undefined })
      .then((r) => r.data),
  upload: (jobId: string, files: File[]) => {
    const form = new FormData();
    form.append("job_id", jobId);
    files.forEach((f) => form.append("files", f));
    return api.post<ResumeItem[]>("/api/resumes/upload", form).then((r) => r.data);
  },
  paste: (payload: { job_id?: string; candidate_label?: string; raw_text: string }) =>
    api.post<ResumeItem>("/api/resumes/paste", payload).then((r) => r.data),
  updateProfile: (
    resumeId: string,
    payload: {
      full_name?: string;
      email?: string | null;
      location?: string | null;
      availability?: string | null;
      extracted_profile: ExtractedResumeProfile;
      profile_reviewed: boolean;
    }
  ) => api.put<ResumeItem>(`/api/resumes/${resumeId}/profile`, payload).then((r) => r.data),
  remove: (resumeId: string) => api.delete(`/api/resumes/${resumeId}`),
};

export const evaluationsApi = {
  list: (params?: {
    job_id?: string;
    recommendation?: string;
    min_score?: number;
    max_score?: number;
    search?: string;
    sort_by?: string;
  }) => api.get<EvaluationSummary[]>("/api/evaluations", { params }).then((r) => r.data),
  run: (jobId: string, resumeIds: string[]) =>
    api
      .post<EvaluationSummary[]>("/api/evaluations/run", {
        job_id: jobId,
        resume_ids: resumeIds,
      })
      .then((r) => r.data),
  get: (id: string) => api.get<EvaluationDetail>(`/api/evaluations/${id}`).then((r) => r.data),
  override: (id: string, decision: string, notes: string) =>
    api
      .patch<EvaluationDetail>(`/api/evaluations/${id}/override`, { decision, notes })
      .then((r) => r.data),
  compare: (evaluationIds: string[]) =>
    api
      .get<{ job_id: string; job_title: string; candidates: EvaluationDetail[] }>(
        "/api/evaluations/compare",
        { params: { evaluation_ids: evaluationIds.join(",") } }
      )
      .then((r) => r.data),
  regenerateQuestions: (id: string) =>
    api
      .post<InterviewQuestion[]>(`/api/evaluations/${id}/questions/regenerate`)
      .then((r) => r.data),
  toggleStarQuestion: (questionId: string, is_starred: boolean) =>
    api
      .patch<InterviewQuestion>(`/api/evaluations/questions/${questionId}/star`, { is_starred })
      .then((r) => r.data),
  addNote: (id: string, author_name: string, content: string) =>
    api
      .post<InterviewNote>(`/api/evaluations/${id}/notes`, { author_name, content })
      .then((r) => r.data),
};

export const reportsApi = {
  evaluationPdfUrl: (evaluationId: string) =>
    `${API_BASE}/api/reports/evaluation/${evaluationId}/pdf`,
  comparisonPdfUrl: (jobId: string) =>
    `${API_BASE}/api/reports/job/${jobId}/comparison-pdf`,
  exportCsvUrl: (jobId: string) => `${API_BASE}/api/reports/job/${jobId}/export-csv`,
};
