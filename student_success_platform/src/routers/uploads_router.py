"""
Authenticated File Serving & India DPDP Act 2023 Privacy Router (P0-8, P0-10).
Replaces the former unauthenticated `/uploads` StaticFiles mount.
"""

from datetime import datetime, timezone
import os
from pathlib import Path
import re

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from privacy_guard import get_dpdp_privacy_notice

from .deps import (
    REPORTS_DIR,
    UPLOADS_DIR,
    flux_db,
    get_current_user,
    normalize_srn,
    state_store,
    verify_student_access,
)
from .schemas import PrivacyConsentRequest

uploads_router = APIRouter(tags=["Protected Uploads & DPDP Privacy"])

_SRN_IN_FILENAME_RE = re.compile(r"(R\d{2}[A-Z]{2}\d{3,4}|STU-\d{3,4})", re.IGNORECASE)


def _authorize_upload_filepath(subpath: str, current_user: dict) -> Path:
    """Resolve upload path strictly inside UPLOADS_DIR and verify ownership (RBAC/IDOR)."""
    safe_rel = subpath.lstrip("/\\")
    if ".." in Path(safe_rel).parts:
        raise HTTPException(status_code=400, detail="Invalid upload path.")

    candidate = (UPLOADS_DIR / safe_rel).resolve()
    try:
        candidate.relative_to(UPLOADS_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid upload path traversal.")

    role = str(current_user.get("role", "")).lower()
    if role not in {"faculty", "admin"}:
        # Student can only access files owned by their SRN
        caller_srn = normalize_srn(str(current_user.get("entity_id", "")))
        match = _SRN_IN_FILENAME_RE.search(os.path.basename(safe_rel))
        owner_srn = normalize_srn(match.group(1)) if match else None
        if not owner_srn:
            # Check student_assignments metadata if filename lacks SRN prefix
            url_like = f"%{os.path.basename(safe_rel)}%"
            res = flux_db.execute_safe(
                "SELECT student_srn FROM student_assignments WHERE submission_text ILIKE :pat LIMIT 1;",
                {"pat": url_like},
            )
            rows = res.get("rows", [])
            if rows:
                owner_srn = normalize_srn(str(rows[0].get("student_srn", "")))
        if not owner_srn or owner_srn != caller_srn:
            raise HTTPException(
                status_code=403,
                detail="Forbidden: You are not authorized to access another student's uploaded submission.",
            )

    if not candidate.exists() or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Uploaded file not found.")
    return candidate


@uploads_router.get("/api/uploads/{filepath:path}")
def download_protected_upload_api(filepath: str, current_user: dict = Depends(get_current_user)):
    """Serve student submissions and uploaded assets ONLY to authenticated owners or faculty."""
    resolved = _authorize_upload_filepath(filepath, current_user)
    return FileResponse(str(resolved))


@uploads_router.get("/uploads/{filepath:path}")
def download_protected_upload_legacy(filepath: str, current_user: dict = Depends(get_current_user)):
    """Authenticated handler blocking unauthenticated legacy `/uploads/*` requests."""
    resolved = _authorize_upload_filepath(filepath, current_user)
    return FileResponse(str(resolved))


@uploads_router.get("/api/privacy/notice")
def get_privacy_notice():
    """Return India DPDP Act 2023 data minimization & retention notice."""
    return {"status": "success", "privacy_notice": get_dpdp_privacy_notice()}


@uploads_router.get("/api/student/{srn}/privacy-consent")
def get_student_privacy_consent(srn: str, current_user: dict = Depends(get_current_user)):
    target_srn = verify_student_access(srn, current_user)
    return {
        "status": "success",
        "consent": state_store.get_privacy_consent(target_srn),
        "privacy_notice": get_dpdp_privacy_notice(),
    }


@uploads_router.post("/api/student/{srn}/privacy-consent")
def update_student_privacy_consent(
    srn: str,
    payload: PrivacyConsentRequest,
    current_user: dict = Depends(get_current_user),
):
    target_srn = verify_student_access(srn, current_user)
    updated_at = datetime.now(timezone.utc).isoformat()
    state_store.set_privacy_consent(
        target_srn,
        ai_tutor_consent=payload.ai_tutor_consent,
        analytics_consent=payload.analytics_consent,
        updated_at=updated_at,
    )
    return {
        "status": "success",
        "consent": state_store.get_privacy_consent(target_srn),
    }


def resolve_safe_report_pdf(filename: str) -> Path:
    """Resolve PDF report strictly inside REPORTS_DIR without directory traversal."""
    clean_name = os.path.basename(filename)
    if clean_name != filename or not clean_name.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Invalid report filename.")
    candidate = (REPORTS_DIR / clean_name).resolve()
    try:
        candidate.relative_to(REPORTS_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid report path.")
    if not candidate.exists():
        raise HTTPException(status_code=404, detail=f"PDF file '{clean_name}' not found.")
    return candidate
