export interface HealthStatus {
  status: string;
  app_name: string;
  database: {
    connected: boolean;
    dialect: string;
    version: string | null;
    latency_ms: number;
    error: string | null;
  };
  ai: {
    mode: string;
    provider: string;
    model: string;
    endpoint_configured: boolean;
    api_key_configured: boolean;
  };
}

export interface StructuredJobRequirements {
  job_title: string;
  seniority_level: string;
  required_experience: string;
  required_years_min: number;
  must_have_skills: string[];
  nice_to_have_skills: string[];
  education_requirements: string;
  responsibilities: string[];
  domain_knowledge: string[];
  important_constraints: string[];
  completeness_warnings: string[];
}

export interface Job {
  id: string;
  title: string;
  department: string;
  seniority_level: string;
  employment_type: string;
  location: string;
  raw_description: string;
  structured_requirements: Partial<StructuredJobRequirements>;
  analysis_status: "DRAFT" | "ANALYSED";
  requirements_reviewed: boolean;
  status: string;
  is_demo: boolean;
  candidate_count: number;
  created_at: string;
  updated_at: string;
}

export interface ExtractedResumeProfile {
  full_name: string;
  email?: string | null;
  phone?: string | null;
  location?: string | null;
  availability?: string | null;
  summary: string;
  years_of_experience: number;
  professional_experience: Array<{
    role: string;
    company: string;
    duration: string;
    highlights: string[];
  }>;
  technical_and_domain_skills: string[];
  projects: Array<{
    name: string;
    summary: string;
    technologies: string[];
    measurable_outcome?: string | null;
  }>;
  education: Array<{
    degree: string;
    institution: string;
    year?: string | null;
  }>;
  certifications: string[];
  achievements: string[];
  employment_timeline: string[];
  measurable_accomplishments: string[];
  extraction_warnings: string[];
}

export interface ResumeItem {
  id: string;
  candidate_id: string | null;
  candidate_code: string | null;
  candidate_name: string | null;
  job_id: string | null;
  file_name: string;
  file_type: string;
  file_size_bytes: number;
  page_count: number | null;
  parse_status: "READY" | "PROCESSING" | "EXTRACTED" | "FAILED";
  error_message: string | null;
  extracted_profile: Partial<ExtractedResumeProfile>;
  profile_reviewed: boolean;
  raw_text_preview: string;
  is_demo: boolean;
  created_at: string;
}

export interface DimensionScoreItem {
  label: string;
  score: number;
  max_score: number;
  percentage: number;
  formula: string;
  penalties_applied: number;
}

export interface EvaluationEvidence {
  id: string;
  requirement_text: string;
  requirement_category: string;
  classification: "Direct" | "Partial" | "Missing" | "Unclear";
  resume_evidence_excerpt: string;
  match_explanation: string;
  confidence: "High" | "Medium" | "Low";
  distinction_note: string;
  is_explicit_in_resume: boolean;
}

export interface InterviewQuestion {
  id: string;
  category: "TECHNICAL" | "PROJECT VERIFICATION" | "MISSING SKILL" | "UNCLEAR CLAIM";
  question: string;
  reason_for_asking: string;
  strong_answer_indicators: string;
  related_requirement: string;
  is_starred: boolean;
}

export interface InterviewNote {
  id: string;
  author_name: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface EvaluationSummary {
  id: string;
  job_id: string;
  job_title: string;
  candidate_id: string;
  candidate_code: string;
  candidate_name: string;
  resume_id: string;
  overall_score: number;
  confidence_score: number;
  recommendation: "Shortlist" | "Human Review" | "Hold" | "Reject";
  recruiter_override_decision: string | null;
  status: string;
  dimension_scores: Record<string, DimensionScoreItem>;
  skill_gaps: string[];
  uncertainties: string[];
  is_demo: boolean;
  created_at: string;
}

export interface EvaluationDetail extends EvaluationSummary {
  recommendation_rationale: string;
  strengths: string[];
  matched_skills: string[];
  partial_skills: string[];
  missing_skills: string[];
  relevant_experience_summary: Array<{
    role: string;
    company: string;
    duration: string;
    highlights: string[];
  }>;
  project_evidence_summary: Array<{
    name: string;
    summary: string;
    technologies: string[];
    measurable_outcome?: string | null;
  }>;
  ai_explanation: string;
  recruiter_decision_notes: string | null;
  ai_provider_used: string;
  ai_model_used: string;
  candidate_location: string | null;
  candidate_availability: string | null;
  extracted_profile: Partial<ExtractedResumeProfile>;
  evidences: EvaluationEvidence[];
  interview_questions: InterviewQuestion[];
  interview_notes: InterviewNote[];
}

export interface DashboardData {
  kpis: {
    total_jobs: number;
    active_jobs: number;
    total_candidates_evaluated: number;
    shortlisted_candidates: number;
    human_review_candidates: number;
    hold_candidates: number;
    reject_candidates: number;
    average_match_score: number;
  };
  recommendation_distribution: Array<{ name: string; value: number }>;
  evaluation_trend: Array<{ date: string; evaluations: number }>;
  recent_activity: Array<{
    id: string;
    event_type: string;
    title: string;
    subtitle: string;
    entity_type: string | null;
    entity_id: string | null;
    is_demo: boolean;
    created_at: string;
  }>;
  active_job_openings: Array<{
    id: string;
    title: string;
    department: string;
    location: string;
    employment_type: string;
    candidate_count: number;
    analysis_status: string;
    is_demo: boolean;
    updated_at: string;
  }>;
  recent_evaluations: Array<{
    id: string;
    candidate_name: string;
    candidate_code: string;
    job_title: string;
    overall_score: number;
    recommendation: string;
    is_demo: boolean;
    created_at: string;
  }>;
}
