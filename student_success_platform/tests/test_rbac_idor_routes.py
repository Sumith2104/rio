"""
API Router RBAC, IDOR, Protected Uploads & Privacy Consent Tests (P0-8, P0-9, P0-10, P1-14)
"""

from fastapi.testclient import TestClient
import pytest

from api_server import app, auth_service
from routers import deps as router_deps


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture()
def student_headers():
    tok = auth_service.create_access_token(
        {
            "sub": "usr_807",
            "user_id": "usr_807",
            "role": "student",
            "entity_id": "R24EA807",
            "email": "student.807@reva.edu.in",
            "display_name": "Student 807",
        }
    )
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture()
def faculty_headers():
    tok = auth_service.create_access_token(
        {
            "sub": "USR_FAC01",
            "user_id": "USR_FAC01",
            "role": "faculty",
            "entity_id": "FAC_AIML_01",
            "email": "ramesh.kumar@reva.edu.in",
            "display_name": "Dr. Ramesh Kumar",
        }
    )
    return {"Authorization": f"Bearer {tok}"}


def test_health_and_privacy_notice(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["security_hardening"]["public_uploads_removed"] is True
    assert body["security_hardening"]["rbac_and_idor_enforced"] is True

    priv = client.get("/api/privacy/notice")
    assert priv.status_code == 200
    assert "2023" in priv.json()["privacy_notice"]["statute"]


def test_unauthenticated_requests_rejected(client):
    for path in (
        "/uploads/submissions/test.png",
        "/api/uploads/submissions/test.png",
        "/api/student/R24EA807/profile",
        "/api/student/R24EA807/assignments",
        "/api/faculty/cohort/students",
        "/api/logs/audit",
        "/api/logs/changes",
        "/api/agent/jobs",
        "/api/models/fairness-audit",
    ):
        assert client.get(path).status_code == 401, f"Expected 401 on {path}"

    assert client.post("/api/pipeline/stream-mark", json={}).status_code == 401


def test_student_idor_and_rbac_enforced(client, student_headers, tmp_path, monkeypatch):
    # Cross-student IDOR blocked
    assert client.get("/api/student/R24EA818/profile", headers=student_headers).status_code == 403
    assert client.get("/api/student/STU-818/assignments", headers=student_headers).status_code == 403
    assert client.get("/api/student/R24EA818/privacy-consent", headers=student_headers).status_code == 403

    # Faculty-only endpoints blocked for student
    assert client.get("/api/faculty/cohort/students", headers=student_headers).status_code == 403
    assert client.get("/api/logs/audit", headers=student_headers).status_code == 403
    assert client.get("/api/agent/jobs", headers=student_headers).status_code == 403
    assert client.get("/api/models/fairness-audit", headers=student_headers).status_code == 403

    # Protected uploads ownership & traversal guard
    up_root = tmp_path / "uploads"
    sub_dir = up_root / "submissions"
    sub_dir.mkdir(parents=True)
    own_file = sub_dir / "R24EA807_demo.png"
    other_file = sub_dir / "R24EA818_secret.png"
    own_file.write_bytes(b"png-own")
    other_file.write_bytes(b"png-other")

    from routers import uploads_router

    monkeypatch.setattr(uploads_router, "UPLOADS_DIR", up_root)

    # Owner can fetch own submission
    assert client.get("/api/uploads/submissions/R24EA807_demo.png", headers=student_headers).status_code == 200
    # Other student cannot fetch peer submission
    assert client.get("/api/uploads/submissions/R24EA818_secret.png", headers=student_headers).status_code == 403
    # Path traversal cannot escape UPLOADS_DIR
    trav = client.get("/api/uploads/%2e%2e/.env", headers=student_headers)
    assert trav.status_code in (400, 403, 404)


def test_dpdp_consent_enforcement(client, student_headers):
    # Revoke AI tutor consent
    res = client.post(
        "/api/student/R24EA807/privacy-consent",
        headers=student_headers,
        json={"ai_tutor_consent": False, "analytics_consent": True},
    )
    assert res.status_code == 200
    assert res.json()["consent"]["ai_tutor_consent"] is False

    # RAG query must honor opt-out (403)
    rag_res = client.post(
        "/api/student/R24EA807/courses/AIML-401/rag-query",
        headers=student_headers,
        json={"query": "Explain chain rule"},
    )
    assert rag_res.status_code == 403

    # Restore consent for subsequent tests
    restore = client.post(
        "/api/student/R24EA807/privacy-consent",
        headers=student_headers,
        json={"ai_tutor_consent": True, "analytics_consent": True},
    )
    assert restore.status_code == 200


def test_faculty_rbac_and_honest_model_card(client, faculty_headers):
    # Cross-faculty profile access rejected
    assert client.get("/api/faculty/FAC_AIML_02/profile", headers=faculty_headers).status_code == 403

    # Honest metadata-backed model card
    card = client.get("/api/models/champion-challenger-architecture", headers=faculty_headers)
    assert card.status_code == 200
    body = card.json()
    assert "Conv-LSTM" in body["temporal_trajectory_component"]["note"]
    assert "Logistic Regression" in body["track_a_uci_research_model"]["selected_model"]
    assert body["track_a_uci_research_model"]["tau_risk_calibrated"] is not None

    # Refresh token endpoint works
    rtok = auth_service.create_refresh_token(
        {
            "sub": "USR_FAC01",
            "user_id": "USR_FAC01",
            "role": "faculty",
            "entity_id": "FAC_AIML_01",
            "email": "ramesh.kumar@reva.edu.in",
            "display_name": "Dr. Ramesh Kumar",
        }
    )
    ref_res = client.post("/api/auth/refresh", json={"refresh_token": rtok})
    assert ref_res.status_code == 200
    assert "access_token" in ref_res.json()
