"""
Feature Verification Suite: F1–F6 & F8
======================================
Tests:
  - F1: Concept-mastery OKF DAG heatmap (student + faculty class aggregate)
  - F2: BKT prerequisite-aware adaptive quiz + SQLite mastery persistence
  - F3: Intervention outcome loop (baseline log -> rescore -> effectiveness table)
  - F4: Claude Vision grading mock + low-confidence/offline FACULTY_REVIEW_REQUIRED (no fake OCR)
  - F5/F6: Uncertainty confidence band + plain-language explanation on academic standing
  - F8: 5-day remedial plan .ics calendar export
"""

import io
import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
from PIL import Image
import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from api_server import app, assignment_mgr, auth_service, flux_db
from routers.deps import state_store


@pytest.fixture
def feature_client(monkeypatch):
    def fake_execute_safe(sql, params=None):
        s_low = sql.lower()
        if "from students" in s_low:
            return {
                "rows": [
                    {
                        "srn": "R24EA818",
                        "student_name": "Rohan Verma",
                        "email": "rohan@reva.edu.in",
                        "program": "B.Tech CSE (AIML)",
                        "semester": 7,
                        "section": "B",
                        "attendance_rate": 64.0,
                        "risk_level": "HIGH",
                        "dropout_probability": 0.68,
                    }
                ]
            }
        if "from ia_question_scores" in s_low:
            return {
                "rows": [
                    {
                        "topic_id": "MATH_CHAIN_RULE",
                        "score_percentage": 32.0,
                        "is_weak": True,
                        "attempts": 5,
                        "avg_pct": 41.0,
                        "weak_count": 3,
                    }
                ]
            }
        if "from assignments" in s_low:
            return {
                "rows": [
                    {
                        "assignment_id": "ASG_01",
                        "title": "Backpropagation Derivation",
                        "problem_statement": "Derive gradient through 2-layer MLP",
                        "max_marks": 10.0,
                        "course_id": "AIML-401",
                        "rubric": [
                            {"criterion": "Chain Rule Formulation", "points": 5.0},
                            {"criterion": "Clarity", "points": 5.0},
                        ],
                    }
                ]
            }
        return {"rows": [], "success": True}

    monkeypatch.setattr(flux_db, "execute_safe", fake_execute_safe)
    monkeypatch.setattr(assignment_mgr.db, "execute_safe", fake_execute_safe)
    return TestClient(app)


def _auth_hdr(role: str, entity_id: str, user_id: str) -> dict:
    tok = auth_service.create_access_token(
        {"sub": user_id, "user_id": user_id, "role": role, "entity_id": entity_id}
    )
    return {"Authorization": f"Bearer {tok}"}


def test_f1_and_f2_dag_heatmap_and_bkt_adaptive_quiz(feature_client, monkeypatch):
    stu_hdr = _auth_hdr("student", "R24EA818", "usr_818")
    fac_hdr = _auth_hdr("faculty", "FAC_AIML_01", "usr_fac01")

    # F1 Student Mastery DAG
    dag_res = feature_client.get(
        "/api/student/R24EA818/courses/AIML-401/mastery-graph?target_concept=DL_BACKPROP",
        headers=stu_hdr,
    )
    assert dag_res.status_code == 200
    dag = dag_res.json()
    assert len(dag["nodes"]) >= 3
    assert len(dag["edges"]) >= 2
    assert any(n["id"] == "MATH_CHAIN_RULE" and n["status"] == "DEFICIT" for n in dag["nodes"])

    # F1 Faculty Class Mastery Heatmap
    fac_dag = feature_client.get(
        "/api/faculty/courses/AIML-401/mastery-heatmap?target_concept=DL_BACKPROP",
        headers=fac_hdr,
    )
    assert fac_dag.status_code == 200
    assert len(fac_dag.json()["nodes"]) >= 3

    # F2 Prerequisite-aware adaptive quiz picks weakest upstream ancestor & persists BKT updates
    drill_res = feature_client.get(
        "/api/student/R24EA818/courses/AIML-401/adaptive-drill?goal_concept=DL_BACKPROP",
        headers=stu_hdr,
    )
    assert drill_res.status_code == 200
    drill = drill_res.json()
    chosen = drill["concept_id"]
    prior_p = drill["bkt_routing"]["bkt_mastery_before"]

    # Submit correct answer multiple times -> BKT mastery increases and persists in SQLite
    sub_res = feature_client.post(
        "/api/student/R24EA818/courses/AIML-401/submit-drill",
        json={"concept_id": chosen, "selected_option_index": 1, "correct_option_index": 1},
        headers=stu_hdr,
    )
    assert sub_res.status_code == 200
    bkt = sub_res.json()["bkt_mastery"]
    assert bkt["p_mastery"] > prior_p
    assert state_store.get_bkt_mastery_map("R24EA818", "AIML-401")[chosen]["p_mastery"] == bkt["p_mastery"]


def test_f3_intervention_outcome_loop(feature_client):
    fac_hdr = _auth_hdr("faculty", "FAC_AIML_01", "usr_fac01")

    log_res = feature_client.post(
        "/api/faculty/interventions/log",
        json={
            "srn": "R24EA818",
            "faculty_id": "FAC_AIML_01",
            "course_id": "AIML-401",
            "intervention_type": "Prerequisite Remedial Workshop",
            "action_notes": "Assigned chain rule drills and 1-on-1 office hours.",
        },
        headers=fac_hdr,
    )
    assert log_res.status_code == 200
    outcome_id = log_res.json()["outcome_tracking"]["outcome_id"]

    rescore_res = feature_client.post(
        f"/api/faculty/interventions/{outcome_id}/rescore",
        json={"current_risk_prob": 0.29, "followup_attendance": 78.0, "notes": "Week 3 rescore"},
        headers=fac_hdr,
    )
    assert rescore_res.status_code == 200
    out = rescore_res.json()["outcome"]
    assert out["status"] == "IMPROVED"
    assert out["risk_delta"] < 0

    list_res = feature_client.get("/api/faculty/interventions/outcomes", headers=fac_hdr)
    assert list_res.status_code == 200
    assert list_res.json()["rescored_count"] >= 1
    assert len(list_res.json()["effectiveness_by_type"]) >= 1


def test_f4_vision_grading_and_honest_fallback(feature_client, tmp_path, monkeypatch):
    # Create tiny synthetic handwritten note image
    img_path = tmp_path / "handwritten_test.png"
    Image.new("RGB", (120, 80), color="white").save(img_path)

    # Case A: Vision unavailable -> NEVER fabricate equations, route to FACULTY_REVIEW_REQUIRED
    monkeypatch.setattr(
        assignment_mgr,
        "_invoke_claude_vision_grader",
        lambda **kwargs: {
            "ocr_mode": "UNAVAILABLE_FACULTY_REVIEW_REQUIRED",
            "confidence": 0.25,
            "recognized_equations": [],
            "rubric_breakdown": [],
            "total_awarded": None,
            "feedback_summary": "Vision unavailable.",
        },
    )
    offline_res = assignment_mgr.evaluate_photo_submission(
        "R24EA818", "ASG_01", str(img_path), "/api/uploads/submissions/handwritten_test.png"
    )
    assert offline_res["status"] == "FACULTY_REVIEW_REQUIRED"
    assert offline_res["requires_faculty_review"] is True
    assert offline_res["recognized_equations"] == []

    # Case B: Vision low confidence (<0.70) -> still routes to FACULTY_REVIEW_REQUIRED
    monkeypatch.setattr(
        assignment_mgr,
        "_invoke_claude_vision_grader",
        lambda **kwargs: {
            "ocr_mode": "AWS_BEDROCK_CLAUDE_VISION",
            "confidence": 0.55,
            "recognized_equations": ["dy/dx = ... (blurry)"],
            "rubric_breakdown": [{"criterion": "Chain Rule Formulation", "max_points": 5.0, "awarded_points": 3.0, "evaluator_note": "Blurry"}],
            "total_awarded": 6.0,
            "feedback_summary": "Needs manual verification.",
        },
    )
    low_conf = assignment_mgr.evaluate_photo_submission(
        "R24EA818", "ASG_01", str(img_path), "/api/uploads/submissions/handwritten_test.png"
    )
    assert low_conf["status"] == "FACULTY_REVIEW_REQUIRED"
    assert low_conf["requires_faculty_review"] is True

    # Case C: High confidence (>=0.70) -> GRADED cleanly with real VLM output
    monkeypatch.setattr(
        assignment_mgr,
        "_invoke_claude_vision_grader",
        lambda **kwargs: {
            "ocr_mode": "AWS_BEDROCK_CLAUDE_VISION",
            "confidence": 0.91,
            "recognized_equations": ["dL/dW1 = dL/dy * dy/dh * dh/dW1"],
            "rubric_breakdown": [
                {"criterion": "Chain Rule Formulation", "max_points": 5.0, "awarded_points": 4.5, "evaluator_note": "Correct"},
                {"criterion": "Clarity", "max_points": 5.0, "awarded_points": 4.5, "evaluator_note": "Legible"},
            ],
            "total_awarded": 9.0,
            "feedback_summary": "Accurate derivation.",
        },
    )
    ok_res = assignment_mgr.evaluate_photo_submission(
        "R24EA818", "ASG_01", str(img_path), "/api/uploads/submissions/handwritten_test.png"
    )
    assert ok_res["status"] == "GRADED"
    assert ok_res["requires_faculty_review"] is False
    assert ok_res["marks_obtained"] == 9.0


def test_f5_f6_f8_uncertainty_summary_and_ics_export(feature_client):
    stu_hdr = _auth_hdr("student", "R24EA818", "usr_818")

    st_res = feature_client.get("/api/student/R24EA818/academic-standing", headers=stu_hdr)
    assert st_res.status_code == 200
    st = st_res.json()
    assert st["uncertainty"]["confidence_level"] in {"high", "medium", "low"}
    assert len(st["plain_language_summary"]) > 20

    ics_res = feature_client.get("/api/student/R24EA818/courses/AIML-401/remedial-plan.ics", headers=stu_hdr)
    assert ics_res.status_code == 200
    assert "text/calendar" in ics_res.headers.get("content-type", "")
    assert "BEGIN:VCALENDAR" in ics_res.text
    assert ics_res.text.count("BEGIN:VEVENT") == 5


def test_f7_ai_ops_metrics_from_ai_call_log(feature_client, monkeypatch):
    stu_hdr = _auth_hdr("student", "R24EA818", "usr_818")
    fac_hdr = _auth_hdr("faculty", "FAC-001", "fac_001")

    # RBAC: Students cannot read faculty ops telemetry
    deny_res = feature_client.get("/api/logs/ops-metrics", headers=stu_hdr)
    assert deny_res.status_code == 403

    fake_rows = [
        {
            "task_type": "RAG_CHAT",
            "model_id": "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
            "input_tokens": 500,
            "output_tokens": 200,
            "latency_ms": 420,
            "status": "SUCCESS",
            "created_at": "2026-12-04T09:00:00Z",
        },
        {
            "task_type": "RAG_CHAT",
            "model_id": "flux-flash",
            "input_tokens": 300,
            "output_tokens": 150,
            "latency_ms": 180,
            "status": "SUCCESS",
            "created_at": "2026-12-04T09:01:00Z",
        },
        {
            "task_type": "RAG_GUARD",
            "model_id": "local_deterministic",
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_ms": 35,
            "status": "REJECT_OR_REGENERATE",
            "created_at": "2026-12-04T09:02:00Z",
        },
    ]
    monkeypatch.setattr(
        auth_service.flux_db,
        "execute_safe",
        lambda sql, params=None: {"success": True, "rows": fake_rows},
    )

    ok_res = feature_client.get("/api/logs/ops-metrics?limit=50", headers=fac_hdr)
    assert ok_res.status_code == 200
    m = ok_res.json()["ops_metrics"]
    assert m["status"] == "ok"
    assert m["total_calls"] == 3
    assert m["provider_counts"]["bedrock"] == 1
    assert m["provider_counts"]["flux"] == 1
    assert m["provider_counts"]["local_fallback"] == 1
    assert m["fallback_rate_pct"] == 66.67
    assert m["guard_reject_rate_pct"] == 33.33
    assert m["estimated_total_cost_usd"] > 0


def test_f10_seed_synthetic_demo_idempotent(tmp_path):
    scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from seed_synthetic_demo import seed_demo
    from local_state_store import LocalStateStore

    tmp_store = LocalStateStore(db_path=tmp_path / "demo_seed.sqlite3")
    first = seed_demo(store=tmp_store)
    second = seed_demo(store=tmp_store)

    assert first["dataset_tag"] == "SYNTHETIC_DEMO_ONLY"
    assert first["is_synthetic"] is True
    assert first["bkt_concepts_seeded"] >= 8
    assert second["bkt_concepts_seeded"] == 0
    assert second["interventions_seeded"] == 0
    assert second["total_intervention_outcomes"] == 2
