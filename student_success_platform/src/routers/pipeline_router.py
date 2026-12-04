"""
Automated Academic Pipeline Router (/api/pipeline/*) — Faculty/Admin Only.
"""

from fastapi import APIRouter, Depends

from automated_pipeline import BatchIAIngestRequest

from .deps import pipeline_mgr, require_faculty, streaming_dispatcher
from .schemas import StreamMarkRequest

pipeline_router = APIRouter(prefix="/api/pipeline", tags=["Automated Academic Pipeline"])


@pipeline_router.post("/ingest-ia-marks")
def automated_batch_ia_ingestion(
    payload: BatchIAIngestRequest,
    _: dict = Depends(require_faculty),
):
    """Execute end-to-end batch IA marks ingestion, risk update, and remedial plan generation."""
    return pipeline_mgr.execute_batch_ia_pipeline(payload)


@pipeline_router.post("/stream-mark")
def stream_single_ia_mark(
    payload: StreamMarkRequest,
    _: dict = Depends(require_faculty),
):
    """Stream single formative mark event with measured processing latency and prerequisite alerts."""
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
