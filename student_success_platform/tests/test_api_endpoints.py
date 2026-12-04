"""
End-to-End FastAPI Route Contract & Privilege Tests (`test_api_endpoints.py`)
=============================================================================
Replaces unauthenticated live-localhost integration tests with hermetic FastAPI
TestClient checks enforcing JWT auth, IDOR self-access, faculty RBAC, and core flows.
"""

from fastapi.testclient import TestClient
import pytest

from api_server import app, auth_service, flux_db


@pytest.fixture
def api_client(monkeypatch):
    def fake_execute_safe(sql, params=None):
        s_low = sql.lower()
        if "from students" in s_low and "where" in s_low and "srn" in s_low:
            return {
                "rows": [
                    {
                        "srn": "R24EA807",
                        "student_name": "Sumith U",
                        "email": "sumithu.dev@gmail.com",
                        "program": "B.Tech CSE (AIML)",
                        "semester": 7,
                        "section": "B",
                        "attendance_rate": 91.0,
                        "risk_level": "LOW",
                        "dropout_probability": 0.12,
                        "assigned_advisor_id": "FAC_AIML_01",
                    }
                ]
            }
        if "from students" in s_low:
            return {
                "rows": [
                    {
                        "id": "R24EA807",
                        "srn": "R24EA807",
                        "name": "Sumith U",
                        "student_name": "Sumith U",
                        "email": "sumithu.dev@gmail.com",
                        "att": 91.0,
                        "prob": 0.12,
                        "risk": "LOW",
                        "ia1": 25.0,
                        "ia2": 26.0,
                    }
                ]
            }
        if "from faculty" in s_low:
            return {"rows": [{"faculty_id": "FAC_AIML_01", "name": "Dr. Ramesh Kumar"}]}
        if "from platform_users" in s_low:
            fid = (params or {}).get("fid", "")
            if "FAC_AIML_01" in str(fid):
                return {"rows": [{"user_id": "usr_fac01", "role": "faculty", "entity_id": "FAC_AIML_01", "display_name": "Dr. Ramesh"}]}
            if "FAC_AIML_02" in str(fid):
                return {"rows": [{"user_id": "usr_fac02", "role": "faculty", "entity_id": "FAC_AIML_02", "display_name": "Prof. Beta"}]}
            return {"rows": []}
        if "from courses" in s_low:
            return {"rows": [{"course_id": "AIML-401", "course_title": "Deep Learning", "instructor_faculty_id": "FAC_AIML_01"}]}
        if "from course_enrollments" in s_low:
            return {
                "rows": [
                    {
                        "srn": "R24EA807",
                        "course_id": "AIML-401",
                        "course_title": "Deep Learning",
                        "credits": 4,
                        "semester": 7,
                        "ia1_score": 25.0,
                        "ia2_score": 26.0,
                        "assignment_score": 9.0,
                        "exam_score": 82.0,
                        "attendance_pct": 91.0,
                        "overall_grade": "A",
                        "instructor_name": "Dr. Ramesh Kumar",
                    }
                ]
            }
        return {"rows": [], "success": True}

    monkeypatch.setattr(flux_db, "execute_safe", fake_execute_safe)
    return TestClient(app)


def _token(role: str, entity_id: str, user_id: str) -> dict:
    tok = auth_service.create_access_token(
        {"sub": user_id, "user_id": user_id, "role": role, "entity_id": entity_id, "email": f"{user_id}@reva.edu.in"}
    )
    return {"Authorization": f"Bearer {tok}"}


def test_student_endpoints_with_auth(api_client):
    hdr = _token("student", "R24EA807", "usr_807")

    r_health = api_client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["security_hardening"]["public_uploads_removed"] is True

    r_prof = api_client.get("/api/student/R24EA807/profile", headers=hdr)
    assert r_prof.status_code == 200
    assert r_prof.json()["data"]["student_name"] == "Sumith U"

    r_standing = api_client.get("/api/student/R24EA807/academic-standing", headers=hdr)
    assert r_standing.status_code == 200
    assert r_standing.json()["risk_tier"] == "LOW"
    assert "uncertainty" in r_standing.json()

    r_courses = api_client.get("/api/student/R24EA807/courses", headers=hdr)
    assert r_courses.status_code == 200
    assert len(r_courses.json()["enrolled_courses"]) >= 1

    r_recs = api_client.get("/api/student/R24EA807/academic-records", headers=hdr)
    assert r_recs.status_code == 200
    assert r_recs.json()["enrolled_subjects_count"] >= 1

    r_diag = api_client.get("/api/student/R24EA807/courses/AIML-401/diagnostic", headers=hdr)
    assert r_diag.status_code == 200
    assert "recommended_remediation_pathway" in r_diag.json()


def test_faculty_endpoints_and_allocation_rbac(api_client):
    fac1_hdr = _token("faculty", "FAC_AIML_01", "usr_fac01")
    fac2_hdr = _token("faculty", "FAC_AIML_02", "usr_fac02")

    assert api_client.get("/api/faculty/FAC_AIML_01/profile", headers=fac1_hdr).status_code == 200
    assert api_client.get("/api/faculty/FAC_AIML_01/mentees", headers=fac1_hdr).status_code == 200
    assert api_client.get("/api/faculty/cohort/at-risk", headers=fac1_hdr).status_code == 200
    assert api_client.get("/api/faculty/courses/AIML-401/blueprint", headers=fac1_hdr).status_code == 200

    # Cross-faculty impersonation blocked (FAC_AIML_02 cannot grade via /FAC_AIML_01/)
    cross_res = api_client.post(
        "/api/faculty/FAC_AIML_01/grades/update",
        json={"srn": "R24EA807", "course_id": "AIML-401", "ia1_score": 25.0},
        headers=fac2_hdr,
    )
    assert cross_res.status_code == 403

    # Authorized FAC_AIML_01 succeeds cleanly
    ok_res = api_client.post(
        "/api/faculty/FAC_AIML_01/grades/update",
        json={
            "srn": "R24EA807",
            "course_id": "AIML-401",
            "ia1_score": 27.5,
            "ia2_score": 28.0,
            "assignment_score": 9.5,
            "exam_score": 88.0,
            "attendance_pct": 94.0,
        },
        headers=fac1_hdr,
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "success"
