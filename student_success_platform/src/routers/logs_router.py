"""
Audit & Change Logging Router (/api/logs/*) — RBAC Protected (Faculty/Admin only).
"""

from fastapi import APIRouter, Depends, Query

from .deps import auth_service, require_faculty

logs_router = APIRouter(prefix="/api/logs", tags=["Audit & Change Logging"])


@logs_router.get("/audit")
def get_audit_trail(
    limit: int = Query(30, ge=1, le=100),
    _: dict = Depends(require_faculty),
):
    """Retrieve immutable security and access event logs from PostgreSQL (Faculty/Admin only)."""
    logs = auth_service.get_recent_audit_logs(limit)
    return {"status": "success", "total_records": len(logs), "logs": logs}


@logs_router.get("/changes")
def get_data_change_trail(
    limit: int = Query(30, ge=1, le=100),
    _: dict = Depends(require_faculty),
):
    """Retrieve marks and attendance ledger modification audit trail (Faculty/Admin only)."""
    changes = auth_service.get_recent_data_changes(limit)
    return {"status": "success", "total_records": len(changes), "changes": changes}


@logs_router.get("/ops-metrics")
def get_ai_ops_metrics(
    limit: int = Query(200, ge=1, le=500),
    _: dict = Depends(require_faculty),
):
    """Retrieve live LLM ops telemetry (latency, fallback rate, guard reject rate, cost/call) from ai_call_log."""
    metrics = auth_service.get_ops_metrics(limit=limit)
    return {"status": "success", "ops_metrics": metrics}
