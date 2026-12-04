"""
Centralized Platform Configuration & Calibrated Threshold Registry (PACD-RAG)
===========================================================================
Disambiguates the three distinct domain thresholds previously overloaded as 'tau':
  - TAU_RISK:         Early-warning dropout probability cutoff (selected via CV recall-vs-alert-load)
  - TAU_MASTERY:      Formative concept mastery threshold on quizzes/assessments (non-punitive)
  - TAU_FAITHFULNESS: RAG lexical/semantic grounding threshold for hallucination guard

Also centralizes documented campus heuristic assumptions and runtime config so no magic
numbers are buried inside prediction or recourse modules.
"""

import os
from pathlib import Path

# Project path anchors (cross-platform, zero hardcoded Windows paths)
SRC_DIR = Path(__file__).resolve().parent
PLATFORM_DIR = SRC_DIR.parent
WORKSPACE_ROOT = PLATFORM_DIR.parent
DEFAULT_MODELS_DIR = WORKSPACE_ROOT / "models"
SSP_MODELS_DIR = PLATFORM_DIR / "models"
DATA_DIR = PLATFORM_DIR / "data"

# Disambiguated Domain Thresholds
TAU_RISK: float = float(os.getenv("PACD_TAU_RISK", "0.42"))
TAU_MASTERY: float = float(os.getenv("PACD_TAU_MASTERY", "0.60"))
TAU_FAITHFULNESS: float = float(os.getenv("PACD_TAU_FAITHFULNESS", "0.65"))

# Uncertainty abstention band around TAU_RISK (conformal / calibrated band)
RISK_UNCERTAINTY_HALF_WIDTH: float = 0.08

# Documented Campus Heuristic Adapter Assumptions (NOT empirically fit on REVA historical outcomes)
CAMPUS_HEURISTIC_CONFIG = {
    "remedial_ia2_boost_marks": 5.5,       # Assumed Saturday remedial gain on /25 scale
    "remedial_credit_recovery": 2,         # Assumed recovered credits after remedial completion
    "remedial_extra_lecture_hours": 4,     # Mandatory Saturday remedial contact hours
    "min_attendance_pct": 75.0,            # University SEE eligibility attendance mandate
    "safe_pass_prob_cutoff": 0.75,         # Pass probability floor for SAFE trajectory
    "recoverable_pass_prob_cutoff": 0.50,  # Pass probability floor after simulated remediation
    "weak_topic_ia_pct": 50.0,             # Formative IA question-level deficit cutoff
    "domain_disclaimer": (
        "Heuristic campus adapter parameters are engineering assumptions for simulation; "
        "UCI-trained ML probabilities are benchmarked on UCI Dataset ID 697, not real REVA cohort outcomes."
    ),
}

# Cloud AI Model Config (P1-11: Configurable, non-legacy default)
DEFAULT_AWS_BEDROCK_MODEL = os.getenv(
    "AWS_BEDROCK_MODEL_ID",
    "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
)
DEFAULT_AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
DEFAULT_FLUX_MODEL = os.getenv("FLUX_AI_MODEL", "flux-flash")
EMBEDDING_MODEL_NAME = os.getenv(
    "PACD_EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2 (ChromaDB Default ONNX)",
)

# Security & Auth Config
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("JWT_REFRESH_EXPIRE_DAYS", "7"))
OTP_TTL_SECONDS = int(os.getenv("OTP_TTL_SECONDS", "300"))        # <= 5 minutes
OTP_MAX_ATTEMPTS = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
OTP_RATE_LIMIT_MAX = int(os.getenv("OTP_RATE_LIMIT_MAX", "3"))
OTP_RATE_LIMIT_WINDOW_SEC = int(os.getenv("OTP_RATE_LIMIT_WINDOW_SEC", "300"))
LOGIN_RATE_LIMIT_MAX = int(os.getenv("LOGIN_RATE_LIMIT_MAX", "5"))
LOGIN_RATE_LIMIT_WINDOW_SEC = int(os.getenv("LOGIN_RATE_LIMIT_WINDOW_SEC", "300"))

# Privacy & Retention (India DPDP Act 2023 compliance)
DATA_RETENTION_DAYS = int(os.getenv("PACD_DATA_RETENTION_DAYS", "365"))
