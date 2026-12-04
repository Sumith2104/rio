"""
Frontend Page Routes & System Health Router.
"""

from fastapi import APIRouter
from fastapi.responses import FileResponse

from .deps import WORKSPACE_ROOT

pages_router = APIRouter()


@pages_router.get("/student", tags=["Page Routing"])
@pages_router.get("/student.html", tags=["Page Routing"])
def get_student_page():
    html_path = WORKSPACE_ROOT / "student.html"
    if html_path.exists():
        return FileResponse(str(html_path), media_type="text/html")
    return {"message": "student.html not found"}


@pages_router.get("/faculty", tags=["Page Routing"])
@pages_router.get("/faculty.html", tags=["Page Routing"])
def get_faculty_page():
    html_path = WORKSPACE_ROOT / "faculty.html"
    if html_path.exists():
        return FileResponse(str(html_path), media_type="text/html")
    return {"message": "faculty.html not found"}


@pages_router.get("/portal", tags=["Page Routing"])
@pages_router.get("/", tags=["Page Routing"])
@pages_router.get("/index.html", tags=["Page Routing"])
def get_portal_gateway():
    html_path = WORKSPACE_ROOT / "index.html"
    if html_path.exists():
        return FileResponse(str(html_path), media_type="text/html")
    return {"platform": "PACD-RAG Smart Campus Intelligence"}


@pages_router.get("/api/health", tags=["System Health"])
def api_health():
    """System health check and registered router manifest."""
    return {
        "status": "ok",
        "platform": "AI-Powered Agentic Smart Campus Intelligence & Student Success Platform",
        "author": "Sumith U (SRN: R24EA807)",
        "institution": "REVA University, Bengaluru",
        "api_documentation": "/docs",
        "security_hardening": {
            "public_uploads_removed": True,
            "rbac_and_idor_enforced": True,
            "parameterized_sql": True,
            "outbound_llm_pii_masking": True,
        },
        "active_databases": {
            "vector_store": "ChromaDB (Port 8001 / local persistent fallback)",
            "relational_cloud_db": "Fluxbase Cloud PostgreSQL",
            "local_state_store": "SQLite WAL (single-host durable state)",
            "ai_gateway": "AWS Bedrock / Flux AI Gateway",
        },
        "registered_routers": {
            "auth": "/api/auth",
            "student": "/api/student",
            "faculty": "/api/faculty",
            "pipeline": "/api/pipeline",
            "logs": "/api/logs",
            "research": "/api/research",
            "agent": "/api/agent",
            "assignments": "/api/assignments",
            "reports": "/api/reports",
            "uploads": "/api/uploads (authenticated)",
        },
    }
