"""
PII Masking & India DPDP Act 2023 Compliance Guard (PACD-RAG)
==============================================================
Masks student PII (names, SRNs, emails, phone numbers) before outbound prompts
are transmitted to external LLM APIs (AWS Bedrock or Flux AI Gateway).
Provides DPDP Act 2023 consent/retention metadata.
"""

import hashlib
import os
import re
from typing import Any, Dict, List, Optional

from platform_config import DATA_RETENTION_DAYS

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_SRN_RE = re.compile(r"\b(?:R\d{2}[A-Z]{2}\d{3,4}|STU-\d{3,4})\b", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\-\s]?)?[6-9]\d{9}(?!\d)")


def pseudonymize_actor(actor_id: str) -> str:
    """Return deterministic non-reversible pseudonym for audit/LLM telemetry."""
    salt = os.getenv("PACD_PII_SALT", "pacd-dpdp-pseudonym-salt")
    digest = hashlib.sha256(f"{salt}:{actor_id}".encode("utf-8")).hexdigest()[:8].upper()
    return f"STU_PSEUDO_{digest}"


def mask_pii_text(
    text: str,
    student_name: Optional[str] = None,
    srn: Optional[str] = None,
    email: Optional[str] = None,
) -> str:
    """Redact emails, phone numbers, SRNs, and explicit student name prior to LLM calls."""
    if not text:
        return text
    masked = _EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    masked = _PHONE_RE.sub("[PHONE_REDACTED]", masked)
    masked = _SRN_RE.sub("[STUDENT_ID]", masked)
    if email and len(email) > 3:
        masked = masked.replace(email, "[EMAIL_REDACTED]")
    if srn and len(srn) > 2:
        masked = re.sub(re.escape(srn), "[STUDENT_ID]", masked, flags=re.IGNORECASE)
    if student_name and len(student_name.strip()) > 2:
        clean_name = student_name.strip()
        masked = re.sub(re.escape(clean_name), "[STUDENT]", masked, flags=re.IGNORECASE)
        first_part = clean_name.split()[0]
        if len(first_part) > 3:
            masked = re.sub(rf"\b{re.escape(first_part)}\b", "[STUDENT]", masked, flags=re.IGNORECASE)
    return masked


def mask_messages_for_llm(
    messages: List[Dict[str, str]],
    student_name: Optional[str] = None,
    srn: Optional[str] = None,
    email: Optional[str] = None,
) -> List[Dict[str, str]]:
    """Return a copy of chat messages with PII masked."""
    out: List[Dict[str, str]] = []
    for m in messages:
        content = m.get("content", "")
        if isinstance(content, str):
            content = mask_pii_text(content, student_name=student_name, srn=srn, email=email)
        out.append({**m, "content": content})
    return out


def get_dpdp_privacy_notice() -> Dict[str, Any]:
    """Return structured privacy & retention policy aligned with India DPDP Act 2023."""
    return {
        "statute": "Digital Personal Data Protection Act, 2023 (India)",
        "data_fiduciary": "REVA University — Smart Campus Intelligence Platform (PACD-RAG)",
        "purpose_limitation": "Academic risk early warning, prerequisite tutoring, and rubric assessment support only.",
        "pii_minimization": "Student names, institutional SRNs, emails, and phone numbers are masked prior to outbound LLM API inference.",
        "retention_days": DATA_RETENTION_DAYS,
        "rights": [
            "Right to access personal academic summary and consent state",
            "Right to withdraw optional AI tutoring consent (POST /api/student/{srn}/privacy-consent)",
            "Right to correction and erasure upon graduation or institutional request",
        ],
    }
