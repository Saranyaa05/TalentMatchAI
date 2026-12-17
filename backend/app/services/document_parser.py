from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF
from docx import Document


SUPPORTED_EXTENSIONS = {".pdf", ".docx"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


class DocumentParseError(Exception):
    """Raised when an uploaded file is unsupported, oversized, corrupted, or unreadable."""


@dataclass
class ParsedDocument:
    file_name: str
    file_type: str
    file_size_bytes: int
    page_count: Optional[int]
    raw_text: str
    content_hash: str


def normalize_text(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.replace("\r\n", "\n").split("\n")]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned.strip()


def compute_content_hash(text: str) -> str:
    canonical = re.sub(r"\s+", " ", text.lower()).strip()
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def derive_dedup_key(raw_text: str, email: Optional[str] = None) -> str:
    """Create a reliable deduplication key from email or normalized text hash."""
    candidate_email = (email or "").strip().lower()
    if not candidate_email:
        match = EMAIL_RE.search(raw_text or "")
        if match:
            candidate_email = match.group(0).lower()
    if candidate_email:
        return f"email:{candidate_email}"
    return f"hash:{compute_content_hash(raw_text)[:32]}"


def parse_uploaded_file(
    file_name: str,
    content: bytes,
    max_bytes: int = 20 * 1024 * 1024,
) -> ParsedDocument:
    """Extract readable text from PDF or DOCX bytes with strict validation."""
    if not file_name:
        raise DocumentParseError("Missing file name.")

    ext = Path(file_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentParseError(
            f"Unsupported file format '{ext or 'unknown'}'. Please upload PDF or DOCX files."
        )

    size_bytes = len(content)
    if size_bytes == 0:
        raise DocumentParseError("The uploaded file is empty (0 bytes).")
    if size_bytes > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise DocumentParseError(f"File exceeds the {max_mb} MB size limit.")

    if ext == ".pdf":
        return _parse_pdf(file_name, content, size_bytes)
    return _parse_docx(file_name, content, size_bytes)


def _parse_pdf(file_name: str, content: bytes, size_bytes: int) -> ParsedDocument:
    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise DocumentParseError(f"Could not open PDF file '{file_name}': {exc}") from exc

    try:
        if doc.needs_pass:
            raise DocumentParseError("PDF is password-protected and cannot be read.")
        page_count = doc.page_count
        pages_text = [page.get_text("text") for page in doc]
    except DocumentParseError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise DocumentParseError(f"Failed reading PDF pages in '{file_name}': {exc}") from exc
    finally:
        doc.close()

    normalized = normalize_text("\n".join(pages_text))
    if len(normalized) < 40:
        raise DocumentParseError(
            "PDF contains insufficient extractable text (it may be scanned/image-only or blank)."
        )

    return ParsedDocument(
        file_name=file_name,
        file_type="pdf",
        file_size_bytes=size_bytes,
        page_count=page_count,
        raw_text=normalized,
        content_hash=compute_content_hash(normalized),
    )


def _parse_docx(file_name: str, content: bytes, size_bytes: int) -> ParsedDocument:
    try:
        doc = Document(io.BytesIO(content))
    except Exception as exc:  # noqa: BLE001
        raise DocumentParseError(f"Could not open DOCX file '{file_name}': {exc}") from exc

    parts: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))

    normalized = normalize_text("\n".join(parts))
    if len(normalized) < 40:
        raise DocumentParseError("DOCX file contains insufficient readable text.")

    return ParsedDocument(
        file_name=file_name,
        file_type="docx",
        file_size_bytes=size_bytes,
        page_count=None,
        raw_text=normalized,
        content_hash=compute_content_hash(normalized),
    )


def parse_pasted_text(raw_text: str, label: Optional[str] = None) -> ParsedDocument:
    """Validate and normalize pasted resume text."""
    normalized = normalize_text(raw_text)
    if len(normalized) < 40:
        raise DocumentParseError(
            "Pasted resume text is too short (minimum 40 characters of meaningful content required)."
        )
    file_name = f"{label.strip()}.txt" if label and label.strip() else "pasted_resume.txt"
    return ParsedDocument(
        file_name=file_name,
        file_type="text",
        file_size_bytes=len(normalized.encode("utf-8")),
        page_count=1,
        raw_text=normalized,
        content_hash=compute_content_hash(normalized),
    )
