"""
Research Extensions, Model Architecture & Benchmarking Router (Honest Claims — P0-1..5).
"""

from fastapi import APIRouter, Depends, HTTPException

from platform_config import TAU_FAITHFULNESS, TAU_MASTERY, TAU_RISK

from .deps import (
    auto_prereq_service,
    cold_start_service,
    conversation_memory,
    counterfactual_engine,
    fairness_service,
    get_current_user,
    lms_service,
    model_metadata,
    notification_service,
    rag_engine,
    rag_evaluator,
    rag_guard,
    require_faculty,
    state_store,
    streaming_dispatcher,
    temporal_service,
    verify_student_access,
)
from .schemas import (
    ChatMessageRequest,
    ColdStartRequest,
    CounterfactualSimulationRequest,
    LMSEventIngestRequest,
    NotificationDispatchRequest,
    StreamMarkRequest,
    SyllabusExtractRequest,
)

research_router = APIRouter(prefix="/api/research", tags=["Research Extensions & Model Card"])
models_router = APIRouter(tags=["Predictive ML Models & System Endpoints"])


@models_router.get("/api/models/champion-challenger-architecture")
def get_prediction_model_architecture(_: dict = Depends(get_current_user)):
    """
    Return honest, metadata-driven specification of the UCI Track A CV-selected model,
    Platt-calibrated operating threshold (tau_risk), and Track B same-task comparison.
    """
    meta = model_metadata or {}
    cal = meta.get("calibration", {})
    track_b = meta.get("track_b_same_task_comparison", {})
    return {
        "status": "success",
        "system_name": "PACD-RAG Academic Early Warning & Tutoring Platform",
        "track_a_uci_research_model": {
            "selected_model": meta.get("selected_algorithm", "Logistic Regression"),
            "selection_criterion": meta.get(
                "selection_protocol",
                "Strictly 5-fold Stratified CV out-of-fold selection on X_train; X_test evaluated once.",
            ),
            "calibration_method": cal.get("method_selected_on_cv", "sigmoid"),
            "cv_brier_scores": cal.get("cv_brier_scores", {}),
            "tau_risk_calibrated": cal.get("cv_tuned_tau_risk", TAU_RISK),
            "tau_mastery": TAU_MASTERY,
            "tau_faithfulness": TAU_FAITHFULNESS,
            "calibrated_holdout_metrics": meta.get("calibrated_test_metrics_at_cv_tau", {}),
            "uncalibrated_holdout_metrics": meta.get("test_metrics", {}),
            "anti_leakage_protocol": "Strict holdout test split (N=885) isolated prior to 5-Fold Stratified Cross-Validation & Platt calibration",
            "xai_engine": "SHAP Feature Attribution + DiCE-Inspired 25x25 Heuristic Grid",
        },
        "track_b_same_task_ensemble": track_b,
        "temporal_trajectory_component": {
            "name": "OLS Linear Attendance & Score Velocity Heuristic",
            "note": "Uses linear least-squares regression slopes (Conv-LSTM claim removed).",
        },
        "domain_separation_note": "UCI models predict dropout on UCI Higher Education Dataset (N=4,424). Campus risk/recovery uses explicit synthetic/heuristic adapters until institutional longitudinal outcomes are collected.",
    }


@research_router.get("/fairness-audit")
@models_router.get("/api/models/fairness-audit")
def get_fairness_and_bias_audit(_: dict = Depends(require_faculty)):
    """Algorithmic Fairness Audit on seeded synthetic demo cohort (Faculty/Admin only)."""
    return fairness_service.run_full_system_fairness_audit()


@research_router.post("/students/{srn}/simulate-counterfactual")
def research_simulate_counterfactual(
    srn: str, payload: CounterfactualSimulationRequest, current_user: dict = Depends(get_current_user)
):
    target_srn = verify_student_access(srn, current_user)
    return counterfactual_engine.generate_recourse_pathways(
        student_srn=target_srn,
        current_attendance=payload.attendance,
        current_ia1=payload.ia1_marks or 12.0,
        current_ia2=payload.ia2_marks,
        past_sgpa=payload.past_sgpa or 6.5,
    )


@research_router.post("/chat/message")
def research_chat_message(payload: ChatMessageRequest, current_user: dict = Depends(get_current_user)):
    srn = payload.session_id.split("_")[1] if (payload.session_id and "_" in payload.session_id) else str(current_user.get("entity_id", ""))
    target_srn = verify_student_access(srn, current_user)
    consent = state_store.get_privacy_consent(target_srn)
    if not consent.get("ai_tutor_consent", True):
        raise HTTPException(status_code=403, detail="AI tutor consent disabled for this student under DPDP Act 2023.")
    sess_id = conversation_memory.get_or_create_session(target_srn, payload.course_id, payload.session_id)
    enriched_query = conversation_memory.enrich_query_with_history(sess_id, payload.query)
    rag_res = rag_engine.query_subject_rag(payload.course_id, enriched_query, student_srn=target_srn)
    contexts = [s.get("content", "") for s in rag_res.get("retrieved_sources", [])] or [rag_res.get("scaffolded_answer", "")]
    generated_ans = rag_res.get("scaffolded_answer", "")
    guard_report = rag_guard.evaluate_grounding(payload.query, contexts, generated_ans)
    conversation_memory.add_interaction(
        session_id=sess_id,
        user_query=payload.query,
        assistant_response=generated_ans,
        retrieved_contexts=contexts,
        faithfulness_score=guard_report.get("faithfulness_score"),
    )
    return {
        "session_id": sess_id,
        "student_srn": target_srn,
        "query": payload.query,
        "enriched_query": enriched_query,
        "response": generated_ans,
        "faithfulness_evaluation": guard_report,
        "retrieved_sources": rag_res.get("retrieved_sources", []),
        "detected_concept": rag_res.get("detected_concept"),
    }


@research_router.get("/chat/session/{session_id}")
def get_chat_session_history(session_id: str, current_user: dict = Depends(get_current_user)):
    sess = conversation_memory.get_session_history(session_id)
    if isinstance(sess, dict) and sess.get("student_srn"):
        verify_student_access(sess["student_srn"], current_user)
    return sess


@research_router.post("/cold-start-predict")
def predict_cold_start(payload: ColdStartRequest, current_user: dict = Depends(get_current_user)):
    verify_student_access(payload.student_srn, current_user)
    return cold_start_service.predict_new_student_prior(
        student_srn=payload.student_srn,
        student_name=payload.student_name,
        twelfth_marks_pct=payload.twelfth_marks_pct,
        entrance_exam_percentile=payload.entrance_exam_percentile,
        math_proficiency_score=payload.math_proficiency_score,
        admission_stream=payload.admission_stream or "CSE (AI & ML)",
    )


@research_router.get("/students/{srn}/temporal-trajectory")
def research_temporal_trajectory(srn: str, current_user: dict = Depends(get_current_user)):
    target_srn = verify_student_access(srn, current_user)
    return temporal_service.analyze_student_trajectory(
        student_srn=target_srn,
        weekly_attendance_series=[88.0, 85.0, 80.0, 76.0, 72.0, 68.0],
        ia_scores_series=[16.0, 11.5],
        weekly_assignment_delays=[0.0, 0.0, 1.0, 2.0, 3.0, 4.0],
    )


@research_router.post("/curriculum/extract-prerequisites")
@models_router.post("/api/curriculum/extract-prerequisites")
def extract_curriculum_prerequisite_dag(
    payload: SyllabusExtractRequest, _: dict = Depends(require_faculty)
):
    return auto_prereq_service.process_syllabus_text(payload.syllabus_text)


@research_router.post("/lms/events/ingest")
@models_router.post("/api/lms/events/ingest")
def ingest_lms_interaction_event(
    payload: LMSEventIngestRequest, current_user: dict = Depends(get_current_user)
):
    target_srn = verify_student_access(payload.student_srn, current_user)
    return lms_service.ingest_event(
        student_srn=target_srn,
        event_type=payload.event_type,
        course_id=payload.course_id,
        metadata=payload.metadata,
    )


@research_router.get("/students/{srn}/lms-profile")
def research_student_lms_profile(
    srn: str, course_id: str | None = None, current_user: dict = Depends(get_current_user)
):
    target_srn = verify_student_access(srn, current_user)
    return lms_service.compute_engagement_profile(target_srn, course_id)


@research_router.post("/pipeline/stream-mark")
def research_stream_single_ia_mark(
    payload: StreamMarkRequest, _: dict = Depends(require_faculty)
):
    return streaming_dispatcher.process_realtime_mark_event(
        student_srn=payload.student_srn,
        course_id=payload.course_id,
        ia_component=payload.ia_component,
        question_id=payload.question_id,
        marks_obtained=payload.marks_obtained,
        max_marks=payload.max_marks,
        concept_tag=payload.concept_tag,
        evaluator_id=payload.evaluator_id or "USR_FAC01",
    )


@research_router.get("/rag/quality-benchmark")
@models_router.get("/api/rag/quality-benchmark")
def get_rag_quality_benchmark(_: dict = Depends(get_current_user)):
    return rag_evaluator.run_benchmark_suite()


@models_router.post("/api/notifications/dispatch")
def general_dispatch_notification(
    payload: NotificationDispatchRequest, _: dict = Depends(require_faculty)
):
    if payload.notification_type == "assignment":
        res = notification_service.notify_assignment(
            title=payload.title or "New Course Assignment",
            due_date=payload.due_date or "2026-11-10",
            marks=payload.marks or "10 Marks",
            course=payload.course_id or "AIML-401 Deep Learning",
            target_srn=payload.student_srn or "STU-807",
        )
    elif payload.notification_type == "attendance":
        res = notification_service.notify_attendance_alert(
            attendance_rate=payload.attendance_rate or "68.0%",
            threshold=payload.threshold or "75.0%",
            course=payload.course_id or "AIML-401 Deep Learning",
            target_srn=payload.student_srn or "STU-807",
        )
    else:
        res = notification_service.notify_material_uploaded(
            title=payload.title or "Course Material Uploaded",
            unit_name=payload.unit_name or "Unit 3: Deep Neural Networks",
            uploaded_by=payload.uploaded_by or "Dr. Ramesh Kumar",
            course=payload.course_id or "AIML-401 Deep Learning",
            target_srn=payload.student_srn or "STU-807",
        )
    return {"status": "success", "notification": res}
