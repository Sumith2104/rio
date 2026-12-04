"""
Assignments Management Router (/api/assignments/*) — RBAC & IDOR Enforced.
"""

from fastapi import APIRouter, Depends

from .deps import (
    assignment_mgr,
    get_current_user,
    require_faculty,
    verify_student_access,
)
from .schemas import AutoGradeRequest, StudentAssignmentSubmitRequest

assignments_router = APIRouter(prefix="/api/assignments", tags=["Assignments Management"])


@assignments_router.get("/course/{course_id}")
def get_course_assignments(course_id: str, _: dict = Depends(require_faculty)):
    """List all assignments distributed in a course (Faculty/Admin)."""
    return assignment_mgr.get_course_assignments(course_id)


@assignments_router.get("/student/{srn}")
def get_assignments_by_student(srn: str, current_user: dict = Depends(get_current_user)):
    """List assignments for a student (enforces self-access or faculty)."""
    target_srn = verify_student_access(srn, current_user)
    return assignment_mgr.get_student_assignments(target_srn)


@assignments_router.post("/{assignment_id}/student/{srn}/submit")
def submit_assignment_for_student(
    assignment_id: str,
    srn: str,
    payload: StudentAssignmentSubmitRequest,
    current_user: dict = Depends(get_current_user),
):
    """Submit student text solution (enforces self-access or faculty)."""
    target_srn = verify_student_access(srn, current_user)
    return assignment_mgr.submit_student_assignment(target_srn, assignment_id, payload.submission_text)


@assignments_router.post("/{assignment_id}/auto-grade")
def auto_grade_student_submission(
    assignment_id: str,
    payload: AutoGradeRequest,
    _: dict = Depends(require_faculty),
):
    """AI auto-grader (Faculty/Admin only)."""
    return assignment_mgr.auto_grade_submission(payload.student_srn, assignment_id)
