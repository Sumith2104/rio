"""
REVA Smart Campus Intelligence Platform — Modular FastAPI Application Entrypoint
===============================================================================
Split into dedicated routers under `src/routers/` (P1-14):
  - `auth_router` (/api/auth/*)
  - `uploads_router` (/api/uploads/*, /uploads/*, /api/privacy/*) — replaces public static /uploads (P0-8, P0-10)
  - `student_router` (/api/student/*) — RBAC + IDOR enforced (P0-9)
  - `faculty_router` (/api/faculty/*) — Faculty/Admin RBAC enforced (P0-9)
  - `pipeline_router` (/api/pipeline/*)
  - `logs_router` (/api/logs/*)
  - `research_router` & `models_router` (/api/research/*, /api/models/*)
  - `agent_router` (/api/agent/*)
  - `assignments_router` (/api/assignments/*)
  - `pages_router` (/, /student, /faculty, /portal, /api/health, /api/reports/*)
"""

import logging
import os
import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
import uvicorn

SRC_DIR = Path(__file__).resolve().parent
BASE_DIR = SRC_DIR.parent
WORKSPACE_ROOT = BASE_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from routers.agent_router import agent_router, reports_router
from routers.assignments_router import assignments_router
from routers.auth_router import auth_router
from routers.deps import (  # noqa: F401 (backwards-compatible exports)
    agent_orchestrator,
    assignment_mgr,
    auth_service,
    auto_prereq_service,
    aws_ai,
    cold_start_service,
    conversation_memory,
    counterfactual_engine,
    fairness_service,
    flux_ai,
    flux_db,
    lms_service,
    ml_pipeline,
    notification_service,
    pipeline_mgr,
    pkg,
    rag_engine,
    rag_evaluator,
    rag_guard,
    report_tool,
    state_store,
    streaming_dispatcher,
    temporal_service,
    verify_faculty_privileges,
    weak_rag_engine,
)
from routers.faculty_router import faculty_router
from routers.logs_router import logs_router
from routers.pages_router import pages_router
from routers.pipeline_router import pipeline_router
from routers.research_router import models_router, research_router
from routers.student_router import student_router
from routers.uploads_router import uploads_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="REVA Smart Campus Intelligence & Student Success Platform (PACD-RAG)",
    description=(
        "Modular, RBAC-hardened Academic Intelligence API separating Student and Faculty operations. "
        "Integrates ML Risk Modeling, SHAP XAI, Subject-Scoped RAG, and Fluxbase Cloud DB."
    ),
    version="2.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NoCacheMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
        return response


app.add_middleware(NoCacheMiddleware)

css_dir = WORKSPACE_ROOT / "css"
js_dir = WORKSPACE_ROOT / "js"
if css_dir.exists():
    app.mount("/css", StaticFiles(directory=str(css_dir)), name="css")
if js_dir.exists():
    app.mount("/js", StaticFiles(directory=str(js_dir)), name="js")

app.include_router(auth_router)
app.include_router(uploads_router)
app.include_router(student_router)
app.include_router(faculty_router)
app.include_router(pipeline_router)
app.include_router(logs_router)
app.include_router(research_router)
app.include_router(models_router)
app.include_router(agent_router)
app.include_router(reports_router)
app.include_router(assignments_router)
app.include_router(pages_router)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8002"))
    uvicorn.run(app, host="0.0.0.0", port=port)
