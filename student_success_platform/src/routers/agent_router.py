"""
Autonomous Agent Orchestrator Router (/api/agent/*) — Faculty/Admin Only.
"""

import os
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .deps import BASE_DIR, MAX_UPLOAD_BYTES, agent_orchestrator, report_tool, require_faculty

agent_router = APIRouter(prefix="/api/agent", tags=["Autonomous Agent Orchestrator"])
reports_router = APIRouter(prefix="/api/reports", tags=["Academic Reports"])


@agent_router.post("/upload")
async def upload_document_to_agent(
    file: UploadFile = File(...),
    course_id: str = Form("AIML-401"),
    faculty_id: str = Form("USR_FAC01"),
    current_user: dict = Depends(require_faculty),
):
    """Ingest uploaded faculty document through autonomous AgentOrchestrator (path/size guarded)."""
    safe_name = os.path.basename(file.filename or "upload.txt")
    if not safe_name:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds 15MB limit.")

    temp_dir = BASE_DIR / "temp_uploads"
    temp_dir.mkdir(parents=True, exist_ok=True)
    save_path = (temp_dir / safe_name).resolve()
    save_path.relative_to(temp_dir.resolve())
    with open(save_path, "wb") as f:
        f.write(content)

    eff_fac = current_user.get("entity_id") or faculty_id
    return agent_orchestrator.process_faculty_upload(
        file_path=str(save_path),
        course_id=course_id,
        faculty_id=eff_fac,
    )


@agent_router.get("/jobs")
def list_agent_execution_jobs(limit: int = 15, _: dict = Depends(require_faculty)):
    return agent_orchestrator.list_recent_jobs(limit=limit)


@agent_router.get("/jobs/{job_id}")
def get_agent_job_details(job_id: str, _: dict = Depends(require_faculty)):
    job = agent_orchestrator.get_job_status(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Agent job not found")
    return job


@reports_router.get("/course/{course_id}/generate-pdf")
def generate_and_download_pdf_report(
    course_id: str,
    faculty_id: str = "USR_FAC01",
    _: dict = Depends(require_faculty),
):
    """Download formatted course performance PDF report compiled by the agent (Faculty/Admin only)."""
    rep = report_tool.generate_course_summary_pdf(course_id, faculty_id)
    filepath = rep.get("report_filepath")
    if filepath and os.path.exists(filepath):
        return FileResponse(filepath, media_type="application/pdf", filename=rep.get("report_filename"))
    return rep
