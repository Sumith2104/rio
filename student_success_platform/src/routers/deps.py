"""
Shared Runtime Singletons & Security/RBAC/IDOR Dependencies (P0-8, P0-9, P1-14).
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import joblib
from fastapi import Depends, HTTPException, Query, Request

SRC_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = SRC_DIR.parent
WORKSPACE_ROOT = BASE_DIR.parent

for p in (str(SRC_DIR), str(WORKSPACE_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from agent_orchestrator import AgentOrchestrator
from assignment_manager_tool import AssignmentManagerTool
from auth_service import AuthService
from auto_prerequisite_service import AutoPrerequisiteExtractor
from automated_pipeline import AutomatedPipelineManager
from aws_bedrock_service import AWSBedrockService
from bkt_mastery_service import BKTMasteryService
from cold_start_service import ColdStartBootstrapper
from conversation_memory_service import ConversationMemoryService
from counterfactual_service import CounterfactualRecourseEngine
from fairness_audit_service import FairnessAuditService
from flux_ai_service import FluxAIService
from fluxbase_client import FluxbaseClient
from lms_engagement_service import LMSEngagementService
from local_state_store import state_store
from notification_service import notification_service as notification_service
from platform_config import DEFAULT_MODELS_DIR, TAU_RISK
from prerequisite_graph import PrerequisiteKnowledgeGraph
from rag_benchmark_evaluator import RAGBenchmarkEvaluator
from rag_guard_service import RAGFaithfulnessGuard
from report_generator_tool import ReportGeneratorTool
from streaming_ingestion_service import StreamingIngestionDispatcher
from subject_rag_engine import SubjectRAGEngine
from temporal_trajectory_service import TemporalTrajectoryService
from weak_topic_rag_engine import WeakTopicRAGEngine

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
UPLOADS_DIR = WORKSPACE_ROOT / "uploads"
SUBMISSIONS_UPLOADS_DIR = UPLOADS_DIR / "submissions"
REPORTS_DIR = BASE_DIR / "reports"
SUBMISSIONS_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Shared service singletons
flux_db = FluxbaseClient()
rag_engine = SubjectRAGEngine()
flux_ai = FluxAIService()
auth_service = AuthService()
aws_ai = AWSBedrockService()
weak_rag_engine = WeakTopicRAGEngine()
pipeline_mgr = AutomatedPipelineManager()
fairness_service = FairnessAuditService()
counterfactual_engine = CounterfactualRecourseEngine()
rag_guard = RAGFaithfulnessGuard()
conversation_memory = ConversationMemoryService(store=state_store)
cold_start_service = ColdStartBootstrapper()
temporal_service = TemporalTrajectoryService()
auto_prereq_service = AutoPrerequisiteExtractor()
lms_service = LMSEngagementService(store=state_store)
streaming_dispatcher = StreamingIngestionDispatcher(state_store=state_store)
rag_evaluator = RAGBenchmarkEvaluator()
agent_orchestrator = AgentOrchestrator()
assignment_mgr = AssignmentManagerTool(flux_db)
report_tool = ReportGeneratorTool(flux_db)

graph_json = BASE_DIR / "data" / "concept_prerequisites.json"
pkg = PrerequisiteKnowledgeGraph(str(graph_json))
bkt_service = BKTMasteryService(pkg, store=state_store)

calibrated_path = DEFAULT_MODELS_DIR / "calibrated_model_pipeline.joblib"
selected_path = DEFAULT_MODELS_DIR / "selected_model_pipeline.joblib"
ml_pipeline = (
    joblib.load(calibrated_path)
    if calibrated_path.exists()
    else (joblib.load(selected_path) if selected_path.exists() else None)
)
meta_path = DEFAULT_MODELS_DIR / "model_metadata.json"
model_metadata: Dict[str, Any] = {}
if meta_path.exists():
    with open(meta_path, "r", encoding="utf-8") as mf:
        model_metadata = json.load(mf)

_omni_assistant_instance = None


def get_omni_assistant():
    global _omni_assistant_instance
    if _omni_assistant_instance is None:
        from omni_assistant_engine import OmniSmartAssistant
        _omni_assistant_instance = OmniSmartAssistant()
    return _omni_assistant_instance


SRN_ALIASES = {
    "STU-807": "R24EA807",
    "USR_807": "R24EA807",
    "STU-818": "R24EA818",
    "USR_818": "R24EA818",
    "STU-842": "R24EA842",
    "USR_842": "R24EA842",
    "STU-801": "R24EA801",
    "USR_801": "R24EA801",
    "STU-895": "R24EA895",
    "USR_895": "R24EA895",
}
REVERSE_SRN_ALIASES = {v: k for k, v in SRN_ALIASES.items() if k.startswith("STU-")}
REVERSE_SRN_MAP = REVERSE_SRN_ALIASES

FACULTY_ALIASES = {
    "USR_FAC01": "FAC_AIML_01",
    "FAC_01": "FAC_AIML_01",
    "FAC01": "FAC_AIML_01",
    "USR_FAC02": "FAC_AIML_02",
    "USR_FAC03": "FAC_AIML_03",
}


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "127.0.0.1"


def safe_resolve_within(base_dir: Path, relative_or_name: str) -> Path:
    """Resolve user-supplied subpath strictly within base_dir, rejecting path traversal."""
    clean_rel = (relative_or_name or "").lstrip("/\\")
    if not clean_rel or ".." in Path(clean_rel).parts:
        raise HTTPException(status_code=400, detail="Invalid file path or traversal attempt rejected.")
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / clean_rel).resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError:
        raise HTTPException(status_code=400, detail="Path traversal outside allowed directory rejected.")
    return candidate


def normalize_srn(srn: str) -> str:
    clean = (srn or "").strip().upper()
    return SRN_ALIASES.get(clean, clean)


def normalize_faculty_id(faculty_id: str) -> str:
    clean = (faculty_id or "").strip().upper()
    return FACULTY_ALIASES.get(clean, clean)


def _extract_bearer_token(request: Request, query_token: Optional[str] = None) -> Optional[str]:
    auth_header = request.headers.get("Authorization") or request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        tok = auth_header[7:].strip()
        if tok:
            return tok
    if query_token:
        return query_token.strip()
    return None


def get_current_user(request: Request, token: Optional[str] = Query(None)) -> Dict[str, Any]:
    """Authenticate caller using signed Bearer JWT access token (fail closed)."""
    raw_token = _extract_bearer_token(request, token)
    if not raw_token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Provide Authorization: Bearer <access_token>.",
        )
    try:
        claims = auth_service.decode_access_token(raw_token, expected_type="access")
        return claims
    except Exception as exc:
        raise HTTPException(status_code=401, detail=str(exc))


def require_faculty(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """Enforce Faculty or Admin role on privileged endpoints (RBAC)."""
    role = str(current_user.get("role", "")).lower()
    if role not in {"faculty", "admin"}:
        raise HTTPException(
            status_code=403,
            detail=f"Forbidden: Faculty or Admin role required (authenticated as '{role}').",
        )
    return current_user


def verify_student_access(srn: str, current_user: Dict[str, Any]) -> str:
    """Enforce IDOR ownership check on /{srn}/* routes; returns canonical normalized SRN."""
    role = str(current_user.get("role", "")).lower()
    target_srn = normalize_srn(srn)
    if role in {"faculty", "admin"}:
        return target_srn
    if role != "student":
        raise HTTPException(status_code=403, detail="Forbidden: invalid role for student resource.")

    caller_candidates = {
        normalize_srn(str(current_user.get("entity_id", ""))),
        normalize_srn(str(current_user.get("user_id", ""))),
        normalize_srn(str(current_user.get("sub", ""))),
    } - {""}
    if target_srn not in caller_candidates:
        raise HTTPException(
            status_code=403,
            detail="Forbidden (IDOR protection): cannot access another student's academic records.",
        )
    return target_srn


def verify_faculty_self_or_admin(faculty_id: str, current_user: Dict[str, Any]) -> str:
    """Ensure faculty caller matches requested faculty_id unless role is admin."""
    role = str(current_user.get("role", "")).lower()
    target_fac = normalize_faculty_id(faculty_id)
    if role == "admin":
        return target_fac
    if role != "faculty":
        raise HTTPException(status_code=403, detail="Forbidden: Faculty role required.")

    caller_ids = {
        normalize_faculty_id(str(current_user.get("entity_id", ""))),
        normalize_faculty_id(str(current_user.get("user_id", ""))),
        normalize_faculty_id(str(current_user.get("sub", ""))),
    } - {""}
    if target_fac not in caller_ids:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: faculty cannot act on behalf of another faculty ID.",
        )
    return target_fac


def lookup_student_record(srn: str) -> Optional[Dict[str, Any]]:
    canonical = normalize_srn(srn)
    legacy = REVERSE_SRN_ALIASES.get(canonical, canonical)
    res = flux_db.execute_safe(
        "SELECT srn, student_name, email, program, semester, section, attendance_rate, risk_level, dropout_probability FROM students WHERE UPPER(srn) IN (:c, :l) LIMIT 1;",
        {"c": canonical, "l": legacy},
    )
    rows = res.get("rows", [])
    return rows[0] if rows else None


def verify_faculty_privileges(faculty_id: str, srn: str, course_id: str) -> Dict[str, Any]:
    """Verify faculty authorization and validate student/course existence with parameterized SQL."""
    fac_clean = normalize_faculty_id(faculty_id)
    user_res = flux_db.execute_safe(
        "SELECT user_id, role, entity_id, display_name FROM platform_users WHERE (UPPER(entity_id) = :fid OR UPPER(user_id) = :fid) AND is_active = TRUE LIMIT 1;",
        {"fid": fac_clean},
    )
    user_rows = user_res.get("rows", [])
    if not user_rows:
        # Fallback if legacy raw ID provided
        user_res = flux_db.execute_safe(
            "SELECT user_id, role, entity_id, display_name FROM platform_users WHERE (UPPER(entity_id) = :raw OR UPPER(user_id) = :raw) AND is_active = TRUE LIMIT 1;",
            {"raw": faculty_id.strip().upper()},
        )
        user_rows = user_res.get("rows", [])
    if not user_rows:
        raise HTTPException(status_code=403, detail=f"Unauthorized: Account '{faculty_id}' not found.")

    user = user_rows[0]
    if str(user.get("role", "")).lower() not in {"faculty", "admin"}:
        raise HTTPException(status_code=403, detail=f"Forbidden: '{faculty_id}' lacks faculty role.")

    stu = lookup_student_record(srn)
    if not stu:
        raise HTTPException(status_code=404, detail=f"Student with SRN '{srn}' not found.")

    c_res = flux_db.execute_safe(
        "SELECT course_id, course_title, instructor_faculty_id FROM courses WHERE course_id = :course_id LIMIT 1;",
        {"course_id": course_id},
    )
    c_rows = c_res.get("rows", [])
    if not c_rows:
        raise HTTPException(status_code=404, detail=f"Course '{course_id}' not found.")

    return {
        "faculty_id": faculty_id,
        "role": user.get("role"),
        "student_name": stu.get("student_name", srn),
        "course_title": c_rows[0].get("course_title", course_id),
    }


def classify_uncertainty_band(dropout_prob: float) -> Dict[str, Any]:
    """Return calibrated prediction confidence & mentor-abstention indicator (Feature F5)."""
    margin = abs(float(dropout_prob) - float(TAU_RISK))
    if margin >= 0.25:
        confidence = "high"
        abstain = False
    elif margin >= 0.12:
        confidence = "medium"
        abstain = False
    else:
        confidence = "low"
        abstain = True
    band_half = round(max(0.04, 0.14 - margin * 0.25), 3)
    return {
        "confidence_level": confidence,
        "probability_interval": [
            round(max(0.0, dropout_prob - band_half), 4),
            round(min(1.0, dropout_prob + band_half), 4),
        ],
        "abstain_to_mentor": abstain,
        "decision_threshold_tau_risk": TAU_RISK,
    }
