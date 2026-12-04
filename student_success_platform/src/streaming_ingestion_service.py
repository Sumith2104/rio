"""
Real-Time Event-Driven Mark Streaming & Alert Dispatcher (PACD-RAG)
===================================================================
Measures actual processing latency in milliseconds via `time.perf_counter()`
rather than claiming unbenchmarked SLA numbers.
"""

from datetime import datetime, timezone
import time
from typing import Dict, Any, List

from platform_config import CAMPUS_HEURISTIC_CONFIG, TAU_RISK
from local_state_store import state_store as default_state_store


class StreamingIngestionDispatcher:
    def __init__(self, decision_threshold: float = TAU_RISK, state_store=None):
        self.tau_risk = decision_threshold
        self.decision_threshold = decision_threshold
        self.state_store = state_store if state_store is not None else default_state_store
        self.event_stream_log: List[Dict[str, Any]] = []

    def process_realtime_mark_event(
        self,
        student_srn: str,
        course_id: str,
        ia_component: str,
        question_id: str,
        marks_obtained: float,
        max_marks: float,
        concept_tag: str,
        evaluator_id: str = "USR_FAC01",
    ) -> Dict[str, Any]:
        """Process a single mark event with reactive foundational concept alerts."""
        t0 = time.perf_counter()
        if max_marks <= 0:
            raise ValueError(f"max_marks must be positive, got {max_marks}.")
        if marks_obtained < 0 or marks_obtained > max_marks:
            raise ValueError(f"Invalid marks {marks_obtained}. Must be between 0 and {max_marks}.")

        percentage = (marks_obtained / max_marks) * 100.0
        weak_pct = CAMPUS_HEURISTIC_CONFIG["weak_topic_ia_pct"]
        is_sub_par = percentage < weak_pct
        immediate_action_required = is_sub_par and concept_tag in {
            "DL_BACKPROP",
            "MATH_CHAIN_RULE",
            "MATH_PARTIAL_DERIV",
            "ML_GRADIENT_DESCENT",
        }

        event_record = {
            "event_id": f"STRM_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')[:17]}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "student_srn": student_srn,
            "course_id": course_id,
            "ia_component": ia_component,
            "question_id": question_id,
            "marks_obtained": marks_obtained,
            "max_marks": max_marks,
            "percentage": round(percentage, 1),
            "concept_tag": concept_tag,
            "evaluator_id": evaluator_id,
            "is_weak_topic": is_sub_par,
            "realtime_alert_dispatched": immediate_action_required,
        }

        self.event_stream_log.append(event_record)
        if self.state_store is not None:
            self.state_store.append_stream_event(event_record)

        notification = None
        if immediate_action_required:
            notification = {
                "alert_level": "URGENT_INTERVENTION",
                "recipient": f"Faculty Mentor ({evaluator_id})",
                "message": (
                    f"Real-Time Alert: Student {student_srn} scored {marks_obtained}/{max_marks} "
                    f"({round(percentage, 1)}%) on foundational concept '{concept_tag}'."
                ),
            }

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "status": "INGESTED_REALTIME",
            "measured_processing_ms": elapsed_ms,
            "tau_risk": self.tau_risk,
            "event_summary": event_record,
            "reactive_notification": notification,
            "queue_depth": len(self.event_stream_log),
        }
