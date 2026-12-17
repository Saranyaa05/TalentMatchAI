from __future__ import annotations

import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Generic, List, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.logging_utils import configure_logging
from app.schemas import (
    EducationEntry,
    EvidenceAssessmentItem,
    ExperienceEntry,
    ExtractedResumeProfile,
    GeneratedInterviewQuestion,
    InterviewQuestionsOutput,
    MatchingAssessmentOutput,
    ProjectEntry,
    StructuredJobRequirements,
)

logger = configure_logging()

T = TypeVar("T", bound=BaseModel)


class AIProviderError(Exception):
    """Base exception for AI provider failures."""


class MissingAPIKeyError(AIProviderError):
    """Raised when live AI mode is enabled without required API credentials or endpoint."""


class InvalidAIResponseError(AIProviderError):
    """Raised when an AI model returns malformed JSON or fails Pydantic validation."""


@dataclass
class AIResult(Generic[T]):
    data: T
    provider_name: str
    model_name: str


def extract_json_payload(raw_text: str) -> Any:
    """Extract and parse a JSON object from raw model text, handling code fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError as exc:
                raise InvalidAIResponseError(f"Model returned invalid JSON: {exc}") from exc
        raise InvalidAIResponseError("Model response did not contain a valid JSON object.")


def validate_ai_json(raw_text: str, schema_cls: Type[T]) -> T:
    """Parse JSON from model output and strictly validate against a Pydantic schema."""
    payload = extract_json_payload(raw_text)
    if schema_cls is InterviewQuestionsOutput and isinstance(payload, list):
        payload = {"questions": payload}
    try:
        return schema_cls.model_validate(payload)
    except ValidationError as exc:
        raise InvalidAIResponseError(
            f"AI response failed schema validation for {schema_cls.__name__}: {exc}"
        ) from exc


def scrub_protected_fields_for_matching(profile: ExtractedResumeProfile) -> Dict[str, Any]:
    """
    Fairness & privacy guard: remove candidate name, email, phone, and any personal identifiers
    before sending resume evidence to the matching prompt or scoring logic.
    """
    return {
        "summary": profile.summary,
        "years_of_experience": profile.years_of_experience,
        "location": profile.location,
        "availability": profile.availability,
        "professional_experience": [e.model_dump() for e in profile.professional_experience],
        "technical_and_domain_skills": profile.technical_and_domain_skills,
        "projects": [p.model_dump() for p in profile.projects],
        "education": [ed.model_dump() for ed in profile.education],
        "certifications": profile.certifications,
        "achievements": profile.achievements,
        "employment_timeline": profile.employment_timeline,
        "measurable_accomplishments": profile.measurable_accomplishments,
        "extraction_warnings": profile.extraction_warnings,
    }


class AIProvider(ABC):
    """Abstract provider interface keeping all model calls isolated from business logic."""

    provider_name: str
    model_name: str

    @abstractmethod
    def analyze_job_description(
        self, title: str, seniority_level: str, raw_description: str
    ) -> AIResult[StructuredJobRequirements]:
        raise NotImplementedError

    @abstractmethod
    def extract_resume_profile(self, raw_text: str) -> AIResult[ExtractedResumeProfile]:
        raise NotImplementedError

    @abstractmethod
    def evaluate_candidate(
        self,
        job_title: str,
        requirements: StructuredJobRequirements,
        profile: ExtractedResumeProfile,
        raw_resume_text: str,
    ) -> AIResult[MatchingAssessmentOutput]:
        raise NotImplementedError

    @abstractmethod
    def generate_interview_questions(
        self,
        job_title: str,
        requirements: StructuredJobRequirements,
        profile: ExtractedResumeProfile,
        assessment: MatchingAssessmentOutput,
    ) -> AIResult[InterviewQuestionsOutput]:
        raise NotImplementedError


# ==============================================================================
# Configurable Live HTTP Provider (Provider-Independent)
# ==============================================================================

class ConfigurableHTTPProvider(AIProvider):
    """
    Provider-independent HTTP client adapter.
    Supports custom company endpoints without assuming OpenAI formatting, while
    also offering explicit adapters if AI_PROVIDER is set to gemini / openai_compatible / anthropic.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider_name = settings.AI_PROVIDER
        self.model_name = settings.AI_MODEL

        if not settings.has_api_key:
            raise MissingAPIKeyError(
                "AI_API_KEY is not configured. Set AI_API_KEY in .env or switch AI_MODE=mock for development."
            )
        if not settings.AI_API_ENDPOINT.strip():
            raise MissingAPIKeyError(
                "AI_API_ENDPOINT is not configured. Set AI_API_ENDPOINT in .env."
            )

    def _build_request(
        self, task_name: str, system_prompt: str, user_prompt: str, schema_cls: Type[BaseModel]
    ) -> tuple[str, Dict[str, str], Dict[str, Any]]:
        endpoint = self.settings.AI_API_ENDPOINT.strip()
        api_key = self.settings.AI_API_KEY.strip()
        provider = self.settings.AI_PROVIDER.lower().strip()
        schema_json = schema_cls.model_json_schema()

        if provider == "gemini":
            headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
            body = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": 0.1,
                    "responseMimeType": "application/json",
                },
            }
            return endpoint, headers, body

        if provider == "openai_compatible":
            headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
            body = {
                "model": self.model_name,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            return endpoint, headers, body

        if provider == "anthropic":
            headers = {
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            }
            body = {
                "model": self.model_name,
                "max_tokens": 4096,
                "temperature": 0.1,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            return endpoint, headers, body

        # Default neutral company gateway contract (does NOT assume OpenAI format)
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "X-API-Key": api_key,
        }
        body = {
            "task": task_name,
            "model": self.model_name,
            "system_instruction": system_prompt,
            "prompt": user_prompt,
            "response_schema": schema_json,
            "temperature": 0.1,
        }
        return endpoint, headers, body

    def _extract_response_text(self, payload: Dict[str, Any]) -> str:
        provider = self.settings.AI_PROVIDER.lower().strip()
        if provider == "gemini":
            candidates = payload.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts and "text" in parts[0]:
                    return str(parts[0]["text"])
        if provider == "openai_compatible":
            choices = payload.get("choices") or []
            if choices:
                return str(choices[0].get("message", {}).get("content", ""))
        if provider == "anthropic":
            content = payload.get("content") or []
            if content and "text" in content[0]:
                return str(content[0]["text"])

        for key in ("output_text", "text", "content", "result", "response"):
            if key in payload:
                val = payload[key]
                return json.dumps(val) if isinstance(val, (dict, list)) else str(val)
        return json.dumps(payload)

    def _invoke_structured(
        self, task_name: str, system_prompt: str, user_prompt: str, schema_cls: Type[T]
    ) -> AIResult[T]:
        url, headers, body = self._build_request(task_name, system_prompt, user_prompt, schema_cls)
        last_error: Optional[Exception] = None
        retries = self.settings.AI_MAX_RETRIES

        for attempt in range(retries + 1):
            try:
                with httpx.Client(timeout=self.settings.AI_TIMEOUT_SECONDS) as client:
                    resp = client.post(url, headers=headers, json=body)
                if resp.status_code in (401, 403):
                    raise MissingAPIKeyError(f"AI provider rejected credentials (HTTP {resp.status_code}).")
                if resp.status_code == 429:
                    retry_after = resp.headers.get("Retry-After")
                    wait_hint = int(retry_after) if retry_after and retry_after.isdigit() else (4 * (attempt + 1))
                    raise AIProviderError(f"Rate limited by AI provider (HTTP 429). Retry after ~{wait_hint}s.")
                if resp.status_code >= 500:
                    raise AIProviderError(f"Transient AI provider error (HTTP {resp.status_code}).")
                if resp.status_code >= 400:
                    raise AIProviderError(f"AI provider returned HTTP {resp.status_code}: {resp.text[:300]}")

                raw_json = resp.json()
                if isinstance(raw_json, dict) and set(schema_cls.model_fields.keys()).issubset(raw_json.keys()):
                    validated = schema_cls.model_validate(raw_json)
                else:
                    text_out = self._extract_response_text(raw_json if isinstance(raw_json, dict) else {"result": raw_json})
                    validated = validate_ai_json(text_out, schema_cls)

                return AIResult(data=validated, provider_name=self.provider_name, model_name=self.model_name)

            except InvalidAIResponseError:
                raise
            except MissingAPIKeyError:
                raise
            except (httpx.TimeoutException, httpx.RequestError, AIProviderError, json.JSONDecodeError) as exc:
                last_error = exc
                logger.warning("AI call attempt %d/%d failed for task=%s: %s", attempt + 1, retries + 1, task_name, exc)
                if attempt < retries:
                    delay = min(5 * (attempt + 1), 15) if "429" in str(exc) else min(2 ** (attempt + 1), 12)
                    time.sleep(delay)
                continue

        raise AIProviderError(f"AI request failed after {retries + 1} attempts: {last_error}")

    def analyze_job_description(
        self, title: str, seniority_level: str, raw_description: str
    ) -> AIResult[StructuredJobRequirements]:
        system = (
            "You are an expert recruitment requirements analyst. Extract only explicit and strongly implied "
            "job requirements as strict JSON matching the schema. Flag missing or vague details in completeness_warnings."
        )
        prompt = (
            f"Title: {title}\nSeniority: {seniority_level}\n\nJob Description:\n{raw_description}\n\n"
            f"Return valid JSON matching schema: {json.dumps(StructuredJobRequirements.model_json_schema())}"
        )
        return self._invoke_structured("analyze_job_description", system, prompt, StructuredJobRequirements)

    def extract_resume_profile(self, raw_text: str) -> AIResult[ExtractedResumeProfile]:
        system = (
            "You are a factual resume extraction engine. Extract ONLY information explicitly stated in the resume. "
            "NEVER fabricate skills, dates, companies, metrics, or education. Flag ambiguities in extraction_warnings."
        )
        prompt = (
            f"Resume Text:\n{raw_text}\n\n"
            f"Return valid JSON matching schema: {json.dumps(ExtractedResumeProfile.model_json_schema())}"
        )
        return self._invoke_structured("extract_resume_profile", system, prompt, ExtractedResumeProfile)

    def evaluate_candidate(
        self,
        job_title: str,
        requirements: StructuredJobRequirements,
        profile: ExtractedResumeProfile,
        raw_resume_text: str,
    ) -> AIResult[MatchingAssessmentOutput]:
        safe_profile = scrub_protected_fields_for_matching(profile)
        system = (
            "You are an evidence-based recruitment matching analyst. Compare candidate evidence against job requirements. "
            "Do NOT rely on rigid exact-keyword matching: recognize transferable skills and equivalent technologies "
            "(for example, Django/Flask for FastAPI, Next.js/Vue for React, AI/ML/PyTorch/RAG for LLM, SQL/MySQL for PostgreSQL, "
            "GitHub Actions/Docker pipelines for CI/CD) as Partial with a clear transferability note. "
            "Classify each requirement as Direct (explicitly demonstrated in work/projects), Partial (transferable or keyword-only), "
            "Missing (no explicit resume evidence — NEVER treat unmentioned skills as proven lack of capability), or Unclear. "
            "Set role_relevance_assessment ('High', 'Moderate', 'Low', 'Unclear') based on whether the candidate's actual roles and "
            "years of experience are relevant to the job's core engineering/product mission (e.g. 6 years of AI/ML engineering is High "
            "for an AI role even if some specific tool names are unmentioned). "
            "Quote exact resume excerpts. Do NOT compute a final numeric score out of 100. Do NOT infer or use protected characteristics."
        )
        prompt = (
            f"Role: {job_title}\nStructured Requirements:\n{requirements.model_dump_json(indent=2)}\n\n"
            f"Anonymized Candidate Profile:\n{json.dumps(safe_profile, indent=2)}\n\n"
            f"Raw Resume Reference:\n{raw_resume_text[:8000]}\n\n"
            f"Return valid JSON matching schema: {json.dumps(MatchingAssessmentOutput.model_json_schema())}"
        )
        return self._invoke_structured("evaluate_candidate", system, prompt, MatchingAssessmentOutput)

    def generate_interview_questions(
        self,
        job_title: str,
        requirements: StructuredJobRequirements,
        profile: ExtractedResumeProfile,
        assessment: MatchingAssessmentOutput,
    ) -> AIResult[InterviewQuestionsOutput]:
        safe_profile = scrub_protected_fields_for_matching(profile)
        system = (
            "Generate targeted, fair interview questions grounded in specific resume projects, claimed skills, "
            "missing evidence, and unclear claims. Return a JSON object with top-level key 'questions'."
        )
        prompt = (
            f"Role: {job_title}\nRequirements:\n{requirements.model_dump_json()}\n\n"
            f"Candidate Profile:\n{json.dumps(safe_profile)}\n\n"
            f"Gaps & Uncertainties:\n{json.dumps({'gaps': assessment.skill_gaps, 'uncertainties': assessment.uncertainties, 'missing': assessment.missing_skills})}\n\n"
            f"Return a valid JSON object {{\"questions\": [...]}} matching schema: {json.dumps(InterviewQuestionsOutput.model_json_schema())}"
        )
        return self._invoke_structured("generate_interview_questions", system, prompt, InterviewQuestionsOutput)


# ==============================================================================
# Deterministic Evidence-Grounded Mock AI Provider (Dev & Automated Testing)
# ==============================================================================

SKILL_CATALOG = [
    "Python", "TypeScript", "JavaScript", "React", "Next.js", "Vue", "FastAPI", "Django", "Flask",
    "SQL", "PostgreSQL", "MySQL", "MongoDB", "Docker", "Kubernetes", "AWS", "GCP", "Azure",
    "Terraform", "GraphQL", "REST API", "Redis", "Figma", "Design Systems", "Product Discovery",
    "User Research", "Accessibility", "Prototyping", "B2B SaaS", "Data Visualization",
    "Machine Learning", "PyTorch", "TensorFlow", "Scikit-learn", "LLM", "NLP", "RAG", "LangChain",
    "LangGraph", "Agents", "OpenAI", "ETL", "Spark", "Airflow", "dbt", "Snowflake", "CI/CD",
    "GitHub Actions", "Git", "Tailwind CSS", "Node.js", "Java", "Go", "Microservices",
    "System Design", "Product Strategy", "A/B Testing",
]

DOMAIN_CATALOG = [
    "B2B SaaS", "Fintech", "Healthcare", "Analytics", "E-commerce", "Developer Tools",
    "Cloud Infrastructure", "Enterprise Software", "AI / ML", "Data Platforms", "Security",
]

ADJACENT_SKILL_MAP = {
    "PostgreSQL": ["SQL", "MySQL", "MongoDB", "Snowflake", "ETL"],
    "React": ["TypeScript", "JavaScript", "Next.js", "Vue", "Tailwind CSS"],
    "FastAPI": ["Python", "Django", "Flask", "REST API", "Microservices", "Node.js"],
    "REST API": ["FastAPI", "Django", "Flask", "Microservices", "GraphQL", "Node.js"],
    "Python": ["Django", "FastAPI", "Flask", "PyTorch", "Machine Learning"],
    "TypeScript": ["JavaScript", "React", "Next.js"],
    "LLM": ["Machine Learning", "NLP", "PyTorch", "TensorFlow", "RAG", "LangChain", "LangGraph", "Agents", "OpenAI"],
    "Machine Learning": ["LLM", "PyTorch", "TensorFlow", "Scikit-learn", "NLP", "Python"],
    "CI/CD": ["Docker", "GitHub Actions", "Kubernetes", "Terraform", "Git", "AWS"],
    "Design Systems": ["Figma", "Prototyping", "Accessibility"],
    "Product Discovery": ["User Research", "Product Strategy", "A/B Testing"],
    "Accessibility": ["Design Systems", "User Research"],
    "AWS": ["GCP", "Azure", "Docker", "Kubernetes"],
    "Docker": ["Kubernetes", "CI/CD", "AWS", "GCP", "Azure"],
    "Kubernetes": ["Docker", "AWS", "GCP", "Azure", "CI/CD"],
}

CONCEPTUAL_SYNONYMS = {
    "REST API": ["api", "endpoint", "endpoints", "http", "backend service", "microservices"],
    "LLM": ["large language model", "generative ai", "ai/ml", "ai / ml", "ai engineer", "ml engineer", "rag", "prompt"],
    "Machine Learning": ["ai/ml", "ai / ml", "deep learning", "neural", "model training", "inference"],
    "CI/CD": ["continuous integration", "deployment pipeline", "automated deploy", "github actions"],
    "PostgreSQL": ["postgres", "relational database", "database schema", "sql"],
    "Product Discovery": ["customer interview", "user interview", "problem discovery", "product strategy"],
}


class MockAIProvider(AIProvider):
    """
    Deterministic, text-grounded mock AI provider for development & testing without API keys.
    Parses actual JD and resume text rather than returning static hardcoded scores.
    """

    def __init__(self, settings: Settings) -> None:
        self.provider_name = "mock"
        self.model_name = settings.AI_MODEL or "deterministic-mock-v1"

    def _find_skills_in_text(self, text: str) -> List[str]:
        found: List[str] = []
        for skill in SKILL_CATALOG:
            pattern = r"(?<![A-Za-z0-9])" + re.escape(skill) + r"(?![A-Za-z0-9])"
            if re.search(pattern, text, re.IGNORECASE):
                found.append(skill)
        return found

    def analyze_job_description(
        self, title: str, seniority_level: str, raw_description: str
    ) -> AIResult[StructuredJobRequirements]:
        lines = [ln.strip() for ln in raw_description.splitlines() if ln.strip()]
        lower_text = raw_description.lower()

        years_match = re.search(r"(\d+)\s*\+?\s*years?", lower_text)
        years_min = float(years_match.group(1)) if years_match else 0.0
        req_exp = f"{int(years_min)}+ years of relevant experience" if years_min > 0 else "Not explicitly specified"

        must_have: List[str] = []
        nice_to_have: List[str] = []
        responsibilities: List[str] = []
        constraints: List[str] = []

        section = "general"
        for ln in lines:
            low = ln.lower()
            if any(h in low for h in ["nice to have", "preferred", "bonus", "plus"]):
                section = "nice"
            elif any(h in low for h in ["must have", "required", "requirements", "qualifications", "what you bring"]):
                section = "must"
            elif any(h in low for h in ["responsibilities", "what you'll do", "what you will do", "your impact"]):
                section = "resp"
            elif any(h in low for h in ["location", "remote", "hybrid", "onsite", "authorization", "travel", "clearance"]):
                constraints.append(ln.lstrip("-•*0123456789. "))

            skills_in_line = self._find_skills_in_text(ln)
            if section == "nice":
                for s in skills_in_line:
                    if s not in nice_to_have and s not in must_have:
                        nice_to_have.append(s)
            elif section == "resp" and (ln.startswith(("-", "•", "*")) or len(ln) > 25):
                clean_resp = ln.lstrip("-•*0123456789. ").strip()
                if clean_resp and "what you" not in clean_resp.lower() and "responsibilities" not in clean_resp.lower():
                    responsibilities.append(clean_resp)
                for s in skills_in_line:
                    if s not in must_have and s not in nice_to_have:
                        must_have.append(s)
            else:
                for s in skills_in_line:
                    if s not in must_have:
                        must_have.append(s)

        if not must_have:
            all_skills = self._find_skills_in_text(raw_description)
            must_have = all_skills[:5]
            nice_to_have = all_skills[5:8]
        elif not nice_to_have and len(must_have) > 4:
            nice_to_have = must_have[4:]
            must_have = must_have[:4]

        if not responsibilities:
            responsibilities = [
                ln.lstrip("-•* ").strip()
                for ln in lines
                if ln.startswith(("-", "•", "*")) and len(ln) > 15
            ][:5]

        edu_match = re.search(
            r"(bachelor'?s|master'?s|b\.?s\.?|m\.?s\.?|b\.?des|degree[^\n.]{0,60})",
            raw_description,
            re.IGNORECASE,
        )
        education_req = edu_match.group(0).strip() if edu_match else "No degree requirement specified"

        domains = [d for d in DOMAIN_CATALOG if d.lower() in lower_text]
        if not domains and "saas" in lower_text:
            domains.append("B2B SaaS")
        if not domains and ("data" in lower_text or "analytics" in lower_text):
            domains.append("Analytics")

        warnings: List[str] = []
        if len(raw_description.strip()) < 150:
            warnings.append("Job description is brief; consider adding explicit responsibilities and success criteria.")
        if not must_have:
            warnings.append("No specific technical or domain skills detected; review and add must-have skills manually.")
        if years_min == 0:
            warnings.append("Minimum years of experience not explicitly stated in the job description.")

        structured = StructuredJobRequirements(
            job_title=title,
            seniority_level=seniority_level,
            required_experience=req_exp,
            required_years_min=years_min,
            must_have_skills=must_have,
            nice_to_have_skills=nice_to_have,
            education_requirements=education_req,
            responsibilities=responsibilities[:6],
            domain_knowledge=domains or ["General Software / Product"],
            important_constraints=constraints[:4],
            completeness_warnings=warnings,
        )
        return AIResult(data=structured, provider_name=self.provider_name, model_name=self.model_name)

    def extract_resume_profile(self, raw_text: str) -> AIResult[ExtractedResumeProfile]:
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_text)
        phone_match = re.search(r"(?:\+?\d[\d\s().-]{7,}\d)", raw_text)

        # Candidate name heuristic: first non-contact short line
        full_name = "Candidate"
        for ln in lines[:5]:
            if "@" in ln or re.search(r"\d{4}", ln) or len(ln.split()) > 5:
                continue
            if not any(k in ln.lower() for k in ["resume", "curriculum vitae", "summary", "experience", "skills"]):
                full_name = ln.strip("|-• ")
                break

        loc_match = re.search(
            r"(?:Location|Based in|Address)\s*:\s*([^\n|]+)|((?:Seattle|San Francisco|New York|Austin|London|Remote|Bengaluru|Toronto|Berlin)[^\n|]{0,30})",
            raw_text,
            re.IGNORECASE,
        )
        location = (loc_match.group(1) or loc_match.group(2)).strip() if loc_match else None

        avail_match = re.search(r"(?:Notice|Availability)\s*:\s*([^\n|]+)|(\d+\s+weeks?\s+notice|immediate)", raw_text, re.IGNORECASE)
        availability = (avail_match.group(1) or avail_match.group(2)).strip() if avail_match else None

        years_match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+(?:of\s+)?(?:experience|design|engineering|software|product)", raw_text, re.IGNORECASE)
        years_exp = float(years_match.group(1)) if years_match else 0.0

        # Estimate years from year ranges if not explicitly written
        year_ranges = re.findall(r"(20\d{2})\s*[-–—to]+\s*(20\d{2}|present|current)", raw_text, re.IGNORECASE)
        timeline: List[str] = []
        overlap_detected = False
        parsed_intervals: List[tuple[int, int]] = []
        for start_s, end_s in year_ranges:
            start_y = int(start_s)
            end_y = 2026 if end_s.lower() in ("present", "current") else int(end_s)
            if end_y >= start_y:
                parsed_intervals.append((start_y, end_y))
                timeline.append(f"{start_y} - {end_s}")

        for i in range(len(parsed_intervals)):
            for j in range(i + 1, len(parsed_intervals)):
                a1, a2 = parsed_intervals[i]
                b1, b2 = parsed_intervals[j]
                if max(a1, b1) < min(a2, b2):
                    overlap_detected = True

        if years_exp == 0.0 and parsed_intervals:
            min_y = min(iv[0] for iv in parsed_intervals)
            max_y = max(iv[1] for iv in parsed_intervals)
            years_exp = float(max(1, min(max_y - min_y, 25)))

        skills = self._find_skills_in_text(raw_text)

        # Parse sections
        experiences: List[ExperienceEntry] = []
        projects: List[ProjectEntry] = []
        education: List[EducationEntry] = []
        certifications: List[str] = []
        achievements: List[str] = []
        accomplishments: List[str] = []

        current_section = "summary"
        summary_lines: List[str] = []
        current_exp: Optional[ExperienceEntry] = None

        for ln in lines[1:]:
            low = ln.lower().rstrip(":")
            if low in ("experience", "work experience", "professional experience", "employment history"):
                current_section = "experience"
                continue
            if low in ("projects", "key projects", "selected projects"):
                current_section = "projects"
                continue
            if low in ("education", "academic background"):
                current_section = "education"
                continue
            if low in ("certifications", "licenses & certifications"):
                current_section = "certifications"
                continue
            if low in ("achievements", "awards", "honors"):
                current_section = "achievements"
                continue
            if low in ("skills", "technical skills", "core competencies"):
                current_section = "skills"
                continue

            if current_section == "summary" and len(summary_lines) < 4 and "@" not in ln:
                summary_lines.append(ln)
            elif current_section == "experience":
                date_hit = re.search(r"(20\d{2}|19\d{2})\s*[-–—to]+\s*(20\d{2}|present|current)", ln, re.IGNORECASE)
                if date_hit or (" | " in ln and not ln.startswith(("-", "•", "*"))):
                    parts = [p.strip() for p in re.split(r"\s*[|—–@]\s*|\s+at\s+", ln) if p.strip()]
                    role = parts[0] if parts else ln
                    company = parts[1] if len(parts) > 1 else "Organization"
                    dur = date_hit.group(0) if date_hit else (parts[2] if len(parts) > 2 else "Dates unspecified")
                    current_exp = ExperienceEntry(role=role[:120], company=company[:120], duration=dur[:60], highlights=[])
                    experiences.append(current_exp)
                elif ln.startswith(("-", "•", "*")) or current_exp is not None:
                    bullet = ln.lstrip("-•* ").strip()
                    if current_exp is None:
                        current_exp = ExperienceEntry(role="Role", company="Organization", duration="Unspecified", highlights=[bullet])
                        experiences.append(current_exp)
                    else:
                        current_exp.highlights.append(bullet)
                    if re.search(r"\d+%|\$\d+|\d+x|\d+\s*(?:users|seats|customers|teams|ms|seconds|hours)", bullet, re.IGNORECASE):
                        accomplishments.append(bullet)
            elif current_section == "projects":
                clean = ln.lstrip("-•* ").strip()
                proj_skills = self._find_skills_in_text(clean)
                outcome = clean if re.search(r"\d+%|\d+x|\$\d+|\d+\s*(?:users|ms|reduction|increase)", clean, re.IGNORECASE) else None
                projects.append(ProjectEntry(name=clean.split(":")[0][:80], summary=clean, technologies=proj_skills, measurable_outcome=outcome))
                if outcome:
                    accomplishments.append(clean)
            elif current_section == "education":
                clean = ln.lstrip("-•* ").strip()
                yr_m = re.search(r"(19|20)\d{2}", clean)
                parts = [p.strip() for p in re.split(r"\s*[-–|,]\s*", clean) if p.strip()]
                education.append(EducationEntry(
                    degree=parts[0][:120] if parts else clean[:120],
                    institution=parts[1][:120] if len(parts) > 1 else "Institution stated in resume",
                    year=yr_m.group(0) if yr_m else None,
                ))
            elif current_section == "certifications":
                certifications.append(ln.lstrip("-•* ").strip())
            elif current_section == "achievements":
                clean = ln.lstrip("-•* ").strip()
                achievements.append(clean)
                accomplishments.append(clean)

        # Catch quantified metrics anywhere if section headers varied
        if not accomplishments:
            for ln in lines:
                if re.search(r"\b\d+%|\$\d+|\b\d+x\b|\b\d{2,}\s*(?:users|customers|components|pipelines|ms)\b", ln, re.IGNORECASE):
                    clean = ln.lstrip("-•* ").strip()
                    if clean not in accomplishments:
                        accomplishments.append(clean)

        warnings: List[str] = []
        if not experiences:
            warnings.append("No structured work experience section detected; timeline and depth require review.")
        if overlap_detected:
            warnings.append("Overlapping employment date ranges detected; clarify concurrent roles or contract overlap.")
        if not accomplishments:
            warnings.append("No quantified measurable impact metrics explicitly found in resume.")
        if len(raw_text) < 250:
            warnings.append("Resume content is unusually sparse; missing evidence may reflect incomplete document.")

        profile = ExtractedResumeProfile(
            full_name=full_name,
            email=email_match.group(0) if email_match else None,
            phone=phone_match.group(0) if phone_match else None,
            location=location,
            availability=availability,
            summary=" ".join(summary_lines)[:500] or "Candidate profile extracted from uploaded document.",
            years_of_experience=years_exp,
            professional_experience=experiences[:8],
            technical_and_domain_skills=skills,
            projects=projects[:6],
            education=education[:4],
            certifications=certifications[:6],
            achievements=achievements[:6],
            employment_timeline=timeline[:8],
            measurable_accomplishments=accomplishments[:8],
            extraction_warnings=warnings,
        )
        return AIResult(data=profile, provider_name=self.provider_name, model_name=self.model_name)

    def _find_best_excerpt(self, term: str, lines: List[str]) -> Optional[str]:
        pattern = re.compile(re.escape(term), re.IGNORECASE)
        # Prefer lines with action/context outside a bare "Skills:" CSV line
        contextual_hits = [ln for ln in lines if pattern.search(ln) and not ln.lower().startswith("skills")]
        if contextual_hits:
            return contextual_hits[0][:260]
        any_hits = [ln for ln in lines if pattern.search(ln)]
        return any_hits[0][:260] if any_hits else None

    def _is_keyword_only(self, skill: str, profile: ExtractedResumeProfile, lines: List[str]) -> bool:
        """Detect if a skill only sits in a skills list with zero experience/project context."""
        pat = re.compile(r"(?<![A-Za-z0-9])" + re.escape(skill) + r"(?![A-Za-z0-9])", re.IGNORECASE)
        context_blobs = []
        for exp in profile.professional_experience:
            context_blobs.append(f"{exp.role} {' '.join(exp.highlights)}")
        for proj in profile.projects:
            context_blobs.append(f"{proj.name} {proj.summary}")
        if any(pat.search(blob) for blob in context_blobs):
            return False
        # Exclude the entire skills section when checking raw lines for contextual mentions
        in_skills_section = False
        non_skill_lines: List[str] = []
        for ln in lines:
            low = ln.lower().rstrip(":")
            if low in ("skills", "technical skills", "core competencies"):
                in_skills_section = True
                continue
            if low in (
                "experience",
                "work experience",
                "professional experience",
                "employment history",
                "projects",
                "key projects",
                "education",
                "certifications",
                "achievements",
            ):
                in_skills_section = False
            if not in_skills_section and not low.startswith(("skills:", "technical skills:", "core competencies:")):
                non_skill_lines.append(ln)
        return not any(pat.search(ln) for ln in non_skill_lines)

    def evaluate_candidate(
        self,
        job_title: str,
        requirements: StructuredJobRequirements,
        profile: ExtractedResumeProfile,
        raw_resume_text: str,
    ) -> AIResult[MatchingAssessmentOutput]:
        lines = [ln.strip() for ln in raw_resume_text.splitlines() if ln.strip()]
        candidate_skills_lower = {s.lower() for s in profile.technical_and_domain_skills}

        evidences: List[EvidenceAssessmentItem] = []
        matched_skills: List[str] = []
        partial_skills: List[str] = []
        missing_skills: List[str] = []
        strengths: List[str] = []
        skill_gaps: List[str] = []
        uncertainties: List[str] = list(profile.extraction_warnings)

        def evaluate_skill(skill: str, category: str) -> None:
            excerpt = self._find_best_excerpt(skill, lines)
            in_profile = skill.lower() in candidate_skills_lower or excerpt is not None
            if in_profile:
                keyword_only = self._is_keyword_only(skill, profile, lines)
                if keyword_only:
                    partial_skills.append(skill)
                    evidences.append(EvidenceAssessmentItem(
                        requirement_text=skill,
                        requirement_category=category,  # type: ignore[arg-type]
                        classification="Partial",
                        resume_evidence_excerpt=excerpt or f"Listed '{skill}' in skills section.",
                        match_explanation=f"'{skill}' appears as a listed keyword without demonstrated project or role context.",
                        confidence="Medium",
                        distinction_note="Keyword listed without project/experience proof; requires depth verification.",
                        is_explicit_in_resume=True,
                        is_keyword_only_without_context=True,
                    ))
                    uncertainties.append(f"'{skill}' is listed in skills without concrete project outcomes.")
                else:
                    matched_skills.append(skill)
                    evidences.append(EvidenceAssessmentItem(
                        requirement_text=skill,
                        requirement_category=category,  # type: ignore[arg-type]
                        classification="Direct",
                        resume_evidence_excerpt=excerpt or f"Demonstrated {skill} in professional experience.",
                        match_explanation=f"Explicit experience or project evidence demonstrating {skill}.",
                        confidence="High",
                        distinction_note="Explicitly demonstrated in resume work/project history.",
                        is_explicit_in_resume=True,
                        is_keyword_only_without_context=False,
                    ))
                return

            # Check adjacent skills or conceptual equivalents before marking missing evidence
            adjacents = ADJACENT_SKILL_MAP.get(skill, [])
            adj_hit = next((a for a in adjacents if a.lower() in candidate_skills_lower), None)
            concept_hit = None
            if not adj_hit:
                for phrase in CONCEPTUAL_SYNONYMS.get(skill, []):
                    if phrase in raw_resume_text.lower():
                        concept_hit = phrase
                        break

            if adj_hit or concept_hit:
                matched_term = adj_hit or concept_hit or skill
                adj_excerpt = self._find_best_excerpt(matched_term, lines) or f"Uses transferable capability ({matched_term})."
                partial_skills.append(skill)
                evidences.append(EvidenceAssessmentItem(
                    requirement_text=skill,
                    requirement_category=category,  # type: ignore[arg-type]
                    classification="Partial",
                    resume_evidence_excerpt=adj_excerpt,
                    match_explanation=f"Transferable/equivalent capability evidenced via '{matched_term}' (not literal '{skill}' wording).",
                    confidence="Medium",
                    distinction_note="Inferred transferability from related technology/practice; unmentioned exact tool does not prove inability.",
                    is_explicit_in_resume=False,
                ))
                skill_gaps.append(f"No literal '{skill}' mention (transferable '{matched_term}' evidence present).")
            else:
                missing_skills.append(skill)
                evidences.append(EvidenceAssessmentItem(
                    requirement_text=skill,
                    requirement_category=category,  # type: ignore[arg-type]
                    classification="Missing",
                    resume_evidence_excerpt="Not explicitly mentioned in uploaded resume.",
                    match_explanation=f"Resume does not mention '{skill}'. This indicates missing evidence rather than proven lack of capability.",
                    confidence="Medium",
                    distinction_note="Missing evidence in resume — verify in interview rather than assuming inability.",
                    is_explicit_in_resume=False,
                ))
                skill_gaps.append(f"No explicit resume evidence for '{skill}' (missing evidence, not proven gap).")

        for sk in requirements.must_have_skills:
            evaluate_skill(sk, "must_have")
        for sk in requirements.nice_to_have_skills:
            evaluate_skill(sk, "nice_to_have")

        # Experience requirement
        req_yrs = requirements.required_years_min
        cand_yrs = profile.years_of_experience
        if not profile.professional_experience and cand_yrs == 0:
            exp_class = "Unclear"
            exp_expl = "Resume lacks structured employment history or verifiable experience duration."
            exp_conf = "Low"
        elif req_yrs == 0 or cand_yrs >= req_yrs:
            exp_class = "Direct"
            exp_expl = f"Documented {cand_yrs:.1f} years of experience meets or exceeds target ({requirements.required_experience})."
            exp_conf = "High"
            strengths.append(f"Strong experience depth ({cand_yrs:.1f} years across {max(1, len(profile.professional_experience))} roles).")
        elif cand_yrs >= req_yrs * 0.65:
            exp_class = "Partial"
            exp_expl = f"Documented {cand_yrs:.1f} years vs target {req_yrs:.0f}+ years."
            exp_conf = "Medium"
            skill_gaps.append(f"Experience duration ({cand_yrs:.1f} yrs) is slightly below target ({req_yrs:.0f}+ yrs).")
        else:
            exp_class = "Missing"
            exp_expl = f"Documented {cand_yrs:.1f} years is substantially below target ({req_yrs:.0f}+ years)."
            exp_conf = "High"
            skill_gaps.append(f"Experience duration ({cand_yrs:.1f} yrs) below required {req_yrs:.0f}+ yrs.")

        evidences.append(EvidenceAssessmentItem(
            requirement_text=f"Relevant Experience ({requirements.required_experience})",
            requirement_category="experience",
            classification=exp_class,  # type: ignore[arg-type]
            resume_evidence_excerpt="; ".join(profile.employment_timeline[:3]) or f"{cand_yrs:.1f} years reported.",
            match_explanation=exp_expl,
            confidence=exp_conf,  # type: ignore[arg-type]
            distinction_note="Based on explicit resume dates/statements; employment history is not independently verified.",
            is_explicit_in_resume=bool(profile.professional_experience or cand_yrs > 0),
        ))

        # Domain fit
        domain_hits = [d for d in requirements.domain_knowledge if d.lower() in raw_resume_text.lower()]
        if domain_hits:
            domain_fit = "Strong"
            dom_class = "Direct"
            dom_excerpt = self._find_best_excerpt(domain_hits[0], lines) or f"Domain exposure: {', '.join(domain_hits)}."
            strengths.append(f"Relevant domain alignment ({', '.join(domain_hits)}).")
        elif profile.projects or profile.professional_experience:
            domain_fit = "Moderate"
            dom_class = "Partial"
            dom_excerpt = profile.summary[:200]
            uncertainties.append("Domain overlap is indirect; verify problem-space complexity in interview.")
        else:
            domain_fit = "Unclear"
            dom_class = "Unclear"
            dom_excerpt = "Insufficient domain context in resume."

        evidences.append(EvidenceAssessmentItem(
            requirement_text=f"Domain Fit ({', '.join(requirements.domain_knowledge[:3])})",
            requirement_category="domain",
            classification=dom_class,  # type: ignore[arg-type]
            resume_evidence_excerpt=dom_excerpt,
            match_explanation=f"Domain alignment assessed as {domain_fit}.",
            confidence="High" if dom_class == "Direct" else "Medium",
            distinction_note="Assessed from described products/industries in resume.",
            is_explicit_in_resume=dom_class == "Direct",
        ))

        # Evidence of impact
        acc_count = len(profile.measurable_accomplishments)
        if acc_count >= 2:
            impact_lvl = "Strong"
            imp_class = "Direct"
            strengths.append(f"Quantified impact demonstrated ({acc_count} measurable outcomes).")
        elif acc_count == 1:
            impact_lvl = "Moderate"
            imp_class = "Partial"
            uncertainties.append("Only one quantified impact metric found; ask for baseline/before-after context.")
        else:
            impact_lvl = "Weak" if profile.professional_experience else "Unclear"
            imp_class = "Missing" if profile.professional_experience else "Unclear"
            skill_gaps.append("Limited quantified outcomes or before/after impact metrics in resume.")

        evidences.append(EvidenceAssessmentItem(
            requirement_text="Evidence of Measurable Impact",
            requirement_category="impact",
            classification=imp_class,  # type: ignore[arg-type]
            resume_evidence_excerpt="; ".join(profile.measurable_accomplishments[:2]) or "No quantified metrics stated.",
            match_explanation=f"Found {acc_count} measurable accomplishment(s) with numeric outcomes.",
            confidence="High" if acc_count >= 2 else "Medium",
            distinction_note="Missing metrics indicate undocumented impact rather than proven lack of results.",
            is_explicit_in_resume=acc_count > 0,
        ))

        # Practical constraints
        has_overlap_warning = any("overlapping" in w.lower() for w in profile.extraction_warnings)
        if has_overlap_warning:
            constraints_lvl = "Unclear"
            const_class = "Unclear"
            const_excerpt = "; ".join(profile.employment_timeline[:3])
        elif not profile.location and not profile.availability and requirements.important_constraints:
            constraints_lvl = "MinorRisk"
            const_class = "Partial"
            const_excerpt = "Location/availability not explicitly stated."
            uncertainties.append("Location/availability constraint not explicitly confirmed in resume.")
        else:
            constraints_lvl = "Aligned"
            const_class = "Direct"
            const_excerpt = f"Location: {profile.location or 'Not restricted'} | Availability: {profile.availability or 'Standard'}"

        evidences.append(EvidenceAssessmentItem(
            requirement_text="Stability & Practical Constraints",
            requirement_category="constraint",
            classification=const_class,  # type: ignore[arg-type]
            resume_evidence_excerpt=const_excerpt,
            match_explanation="Evaluates timeline clarity and documented practical constraints.",
            confidence="Medium" if const_class != "Direct" else "High",
            distinction_note="Timeline anomalies require neutral candidate clarification.",
            is_explicit_in_resume=True,
        ))

        if matched_skills:
            strengths.insert(0, f"Direct evidence for core skills: {', '.join(matched_skills[:5])}.")

        # Evidence confidence (not the match score!)
        confidence = 88
        if len(raw_resume_text) < 250:
            confidence -= 28
        if not profile.professional_experience:
            confidence -= 22
        if has_overlap_warning:
            confidence -= 8
        confidence -= min(len(uncertainties) * 3, 18)
        confidence = max(30, min(95, confidence))

        explanation = (
            f"Candidate demonstrates {len(matched_skills)} directly evidenced skills and {len(partial_skills)} partial/adjacent matches "
            f"for {job_title}. {len(missing_skills)} required/preferred skills lack documented resume evidence. "
            "All findings reflect resume text only and require human verification for missing or unclear claims."
        )

        # Holistic role relevance assessment (considers role family & domain beyond literal skill keywords)
        role_blob = " ".join(
            [profile.summary] + [f"{e.role} {' '.join(e.highlights)}" for e in profile.professional_experience]
        ).lower()
        target_tokens = {
            t for t in re.findall(r"[a-z]+", job_title.lower())
            if len(t) > 2 and t not in {"senior", "staff", "lead", "junior", "the", "and", "for"}
        }
        if "ai" in job_title.lower() or "ml" in job_title.lower():
            target_tokens.update({"ai", "ml", "machine", "learning", "llm", "data", "software", "engineer"})
        role_token_overlap = sum(1 for tok in target_tokens if tok in role_blob)

        if (matched_skills or partial_skills) and (role_token_overlap >= 1 or domain_hits):
            role_relevance = "High"
        elif matched_skills or len(partial_skills) >= 2 or role_token_overlap >= 2:
            role_relevance = "Moderate"
        elif not profile.professional_experience and not profile.projects:
            role_relevance = "Unclear"
        else:
            role_relevance = "Low"
            if domain_fit == "Moderate" and not matched_skills and not partial_skills:
                domain_fit = "Weak"

        assessment = MatchingAssessmentOutput(
            evidences=evidences,
            matched_skills=matched_skills,
            partial_skills=partial_skills,
            missing_skills=missing_skills,
            strengths=strengths[:5] or ["Profile submitted for structured review."],
            skill_gaps=skill_gaps[:5],
            uncertainties=list(dict.fromkeys(uncertainties))[:5],
            relevant_experience_summary=[e.model_dump() for e in profile.professional_experience[:4]],
            project_evidence_summary=[p.model_dump() for p in profile.projects[:4]],
            domain_fit_assessment=domain_fit,  # type: ignore[arg-type]
            role_relevance_assessment=role_relevance,  # type: ignore[arg-type]
            impact_assessment=impact_lvl,  # type: ignore[arg-type]
            practical_constraints_assessment=constraints_lvl,  # type: ignore[arg-type]
            ai_explanation=explanation,
            overall_evidence_confidence=confidence,
        )
        return AIResult(data=assessment, provider_name=self.provider_name, model_name=self.model_name)

    def generate_interview_questions(
        self,
        job_title: str,
        requirements: StructuredJobRequirements,
        profile: ExtractedResumeProfile,
        assessment: MatchingAssessmentOutput,
    ) -> AIResult[InterviewQuestionsOutput]:
        questions: List[GeneratedInterviewQuestion] = []

        # 1. Technical deep-dive on top matched must-have skill
        if assessment.matched_skills:
            top_skill = assessment.matched_skills[0]
            questions.append(GeneratedInterviewQuestion(
                category="TECHNICAL",
                question=f"Walk through a complex decision or trade-off you made using {top_skill} in production for a role like {job_title}.",
                reason_for_asking=f"Verify depth beyond surface familiarity for core requirement '{top_skill}'.",
                strong_answer_indicators="Explains concrete constraints, alternative options considered, failure modes, and measurable outcome.",
                related_requirement=f"Must-have skill · {top_skill}",
            ))

        # 2. Second technical question on partial/keyword-only skill
        if assessment.partial_skills:
            p_skill = assessment.partial_skills[0]
            questions.append(GeneratedInterviewQuestion(
                category="TECHNICAL",
                question=f"Your resume references {p_skill}; describe a real system or deliverable where you applied it end-to-end.",
                reason_for_asking=f"Resume shows partial or keyword-only evidence for '{p_skill}' without full project context.",
                strong_answer_indicators="Provides specific architecture/implementation details, personal contribution, and lessons learned.",
                related_requirement=f"Skill depth verification · {p_skill}",
            ))

        # 3. Project verification
        if profile.projects or profile.professional_experience:
            proj_name = profile.projects[0].name if profile.projects else f"your work at {profile.professional_experience[0].company}"
            questions.append(GeneratedInterviewQuestion(
                category="PROJECT VERIFICATION",
                question=f"Looking at {proj_name}, which parts did you personally own versus collaborate on, and how did metrics change after launch?",
                reason_for_asking="Confirm individual ownership boundaries and verify before/after impact metrics.",
                strong_answer_indicators="Clear 'I vs. we' ownership split, baseline metrics before launch, and post-launch validation.",
                related_requirement="Evidence of impact & ownership",
            ))

        # 4. Missing skill exploration (non-punitive)
        if assessment.missing_skills:
            m_skill = assessment.missing_skills[0]
            questions.append(GeneratedInterviewQuestion(
                category="MISSING SKILL",
                question=f"We did not see {m_skill} documented on your resume. Have you worked with it or solved similar problems with an alternative tool?",
                reason_for_asking=f"Missing resume evidence for '{m_skill}' — distinguish undocumented experience from a capability gap.",
                strong_answer_indicators="Honest transferability mapping, concrete adjacent examples, and fast ramp-up approach.",
                related_requirement=f"Missing evidence · {m_skill}",
            ))

        # 5. Unclear claim / timeline clarification
        if assessment.uncertainties:
            unc = assessment.uncertainties[0]
            questions.append(GeneratedInterviewQuestion(
                category="UNCLEAR CLAIM",
                question=f"Could you clarify the context around: {unc.rstrip('.')}?",
                reason_for_asking="Resolve ambiguity neutrally before final hiring panel calibration.",
                strong_answer_indicators="Transparent, consistent timeline or context without defensiveness.",
                related_requirement="Timeline & evidence clarity",
            ))

        if not questions:
            questions.append(GeneratedInterviewQuestion(
                category="TECHNICAL",
                question=f"Describe the most challenging problem you solved recently that prepares you for {job_title}.",
                reason_for_asking="Baseline technical and problem-solving calibration.",
                strong_answer_indicators="Structured problem framing, clear execution steps, and verified outcomes.",
                related_requirement=f"Role alignment · {job_title}",
            ))

        return AIResult(
            data=InterviewQuestionsOutput(questions=questions),
            provider_name=self.provider_name,
            model_name=self.model_name,
        )


def get_ai_provider(settings: Optional[Settings] = None) -> AIProvider:
    """Factory returning the configured AI provider (mock or live)."""
    cfg = settings or get_settings()
    mode = cfg.AI_MODE.lower().strip()
    if mode == "mock":
        return MockAIProvider(cfg)
    if mode == "live":
        return ConfigurableHTTPProvider(cfg)
    raise AIProviderError(f"Invalid AI_MODE '{cfg.AI_MODE}'. Expected 'mock' or 'live'.")
