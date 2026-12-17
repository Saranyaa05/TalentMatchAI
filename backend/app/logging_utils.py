from __future__ import annotations

import logging
import re
from typing import Any

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")


def sanitize_log_text(text: Any) -> str:
    """Redact candidate PII (emails, phone numbers) before writing to logs."""
    raw = str(text)
    raw = EMAIL_RE.sub("[REDACTED_EMAIL]", raw)
    raw = PHONE_RE.sub("[REDACTED_PHONE]", raw)
    return raw


class PIIRedactingFilter(logging.Filter):
    """Logging filter that scrubs personal contact details from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = sanitize_log_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    arg if isinstance(arg, (int, float)) else sanitize_log_text(arg)
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: (v if isinstance(v, (int, float)) else sanitize_log_text(v))
                    for k, v in record.args.items()
                }
        return True


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure application logger with PII redaction."""
    logger = logging.getLogger("talentmatch")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
        handler.setFormatter(formatter)
        handler.addFilter(PIIRedactingFilter())
        logger.addHandler(handler)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    return logger
