"""
Security & Privacy Core Unit Tests (P0-6, P0-7, P0-9, P0-10)
===========================================================
Covers:
  - SQL builder identifier validation & SQLi payload escaping/rejection
  - JWT_SECRET_KEY fail-closed validation on missing/weak/legacy secret
  - Short-lived access JWT (<=30m) + refresh token rotation/type enforcement
  - Persistent SQLite HMAC OTP: <=5 min expiry, single-use, attempt lockout, rate limit
  - Relative model path resolution (no hardcoded Windows user paths)
  - PII masking (names, SRNs, emails, phone numbers) & DPDP Act 2023 notice
"""

import os
import time
from pathlib import Path

import pytest

from local_state_store import LocalStateStore
from platform_config import DEFAULT_MODELS_DIR, OTP_MAX_ATTEMPTS, OTP_TTL_SECONDS
from privacy_guard import get_dpdp_privacy_notice, mask_messages_for_llm, mask_pii_text, pseudonymize_actor
from sql_builder import build_safe_update, format_sql_literal, render_sql, validate_identifier


class TestSQLBuilder:
    def test_rejects_sqli_identifiers(self):
        with pytest.raises(ValueError):
            validate_identifier("students; DROP TABLE users;--", allowed={"students"})
        with pytest.raises(ValueError):
            validate_identifier("srn OR 1=1", allowed={"srn", "name"})
        with pytest.raises(ValueError):
            validate_identifier("unknown_col", allowed={"srn", "name"})

    def test_escapes_sqli_string_payloads(self):
        payload = "' OR 1=1; DROP TABLE students; --"
        sql = render_sql(
            "SELECT srn, name FROM students WHERE srn = :srn LIMIT 1;",
            {"srn": payload},
        )
        # Single quotes are doubled so payload stays cleanly inside string literal
        assert "''' OR 1=1; DROP TABLE students; --'" in sql
        assert "::jsonb" in render_sql("SELECT :data::jsonb;", {"data": {"k": "v"}})

    def test_rejects_null_byte_and_non_finite_float(self):
        with pytest.raises(ValueError):
            format_sql_literal("abc\x00def")
        with pytest.raises(ValueError):
            format_sql_literal(float("nan"))

    def test_build_safe_update_whitelist(self):
        sql = build_safe_update(
            "student_submissions",
            {"status": "GRADED", "marks_awarded": 13.5},
            where_col="submission_id",
            where_val="SUB_1",
            allowed_tables={"student_submissions"},
            allowed_cols={"submission_id", "status", "marks_awarded"},
        )
        assert sql == "UPDATE student_submissions SET status = 'GRADED', marks_awarded = 13.5 WHERE submission_id = 'SUB_1';"


class TestAuthSecurityCore:
    def test_fail_closed_jwt_secret(self, monkeypatch):
        from auth_service import _LEGACY_INSECURE_SECRET, get_jwt_secret

        monkeypatch.setenv("JWT_SECRET_KEY", "")
        with pytest.raises(RuntimeError):
            get_jwt_secret()

        monkeypatch.setenv("JWT_SECRET_KEY", "too-short-secret")
        with pytest.raises(RuntimeError):
            get_jwt_secret()

        monkeypatch.setenv("JWT_SECRET_KEY", _LEGACY_INSECURE_SECRET)
        with pytest.raises(RuntimeError):
            get_jwt_secret()

    def test_jwt_access_and_refresh_flow(self, tmp_path):
        from auth_service import AuthService

        svc = AuthService()
        svc.state = LocalStateStore(db_path=tmp_path / "jwt_state.sqlite3")
        user = {
            "user_id": "usr_test",
            "role": "student",
            "entity_id": "R24EA001",
            "email": "student.test@reva.edu.in",
            "display_name": "Test Student",
            "department": "AIML",
        }
        session = svc._issue_session_response(user, method="PASSWORD_BCRYPT", ip_address="127.0.0.1")
        assert session["authenticated"] is True
        assert session["expires_in"] <= 1800

        access_claims = svc.decode_access_token(session["access_token"], expected_type="access")
        assert access_claims["entity_id"] == "R24EA001"
        with pytest.raises(ValueError):
            svc.decode_access_token(session["access_token"], expected_type="refresh")

        refreshed = svc.refresh_access_token(session["refresh_token"])
        assert "access_token" in refreshed
        assert svc.decode_access_token(refreshed["access_token"], expected_type="access")["role"] == "student"

    def test_otp_expiry_single_use_lockout_and_rate_limit(self, tmp_path, monkeypatch):
        from auth_service import AuthService

        svc = AuthService()
        svc.state = LocalStateStore(db_path=tmp_path / "otp_state.sqlite3")
        fake_user = {
            "user_id": "usr_otp",
            "email": "otp.user@reva.edu.in",
            "hashed_password": "",
            "role": "student",
            "entity_id": "R24EA999",
            "display_name": "OTP Tester",
            "department": "AIML",
            "is_active": True,
        }
        monkeypatch.setattr(svc, "find_user", lambda identifier, role=None: fake_user)
        monkeypatch.setattr(svc, "log_audit_event", lambda **kwargs: {"logged": True})
        monkeypatch.setenv("PACD_EXPOSE_DEV_OTP", "true")
        import auth_service as auth_mod

        sent_payloads = []
        monkeypatch.setattr(
            auth_mod,
            "send_email_smtp",
            lambda **kwargs: sent_payloads.append(kwargs) or {"success": True, "transport": "mock_smtp"},
        )

        # 1. Request OTP -> valid <= 5 min TTL, stored hashed in SQLite
        res = svc.request_otp("R24EA999")
        assert res["success"] is True
        assert res["expires_in"] == OTP_TTL_SECONDS <= 300
        otp_code = res["dev_otp"]
        stored = svc.state.get_otp("R24EA999")
        assert stored is not None
        assert stored["otp_hmac"] != otp_code

        # 2. Failed attempts lock out at OTP_MAX_ATTEMPTS
        for i in range(OTP_MAX_ATTEMPTS):
            bad = svc.verify_otp("R24EA999", "000000")
            assert bad["authenticated"] is False
        assert svc.state.get_otp("R24EA999") is None

        # 3. Valid verification succeeds once, then single-use invalidates immediately
        res2 = svc.request_otp("R24EA999")
        otp2 = res2["dev_otp"]
        ok = svc.verify_otp("R24EA999", otp2)
        assert ok["authenticated"] is True
        replay = svc.verify_otp("R24EA999", otp2)
        assert replay["authenticated"] is False

        # 4. Expired OTP is rejected
        res3 = svc.request_otp("R24EA999")
        otp3 = res3["dev_otp"]
        with svc.state._connect() as conn:
            conn.execute("UPDATE otp_records SET expires_at = ?", (time.time() - 10,))
            conn.commit()
        expired = svc.verify_otp("R24EA999", otp3)
        assert expired["authenticated"] is False
        assert "expired" in expired["message"].lower()

        # 5. Per-identifier rate limit triggers after quota exhausted
        blocked = False
        for _ in range(10):
            r = svc.request_otp("R24EA999")
            if r.get("rate_limited"):
                blocked = True
                break
        assert blocked is True


class TestPrivacyAndPaths:
    def test_pii_masking_and_dpdp_notice(self):
        raw = "Student Vikram Patel (SRN R24EA004, vikram.p@reva.edu.in, +91-9876543210) scored 11/30."
        masked = mask_pii_text(
            raw,
            student_name="Vikram Patel",
            srn="R24EA004",
            email="vikram.p@reva.edu.in",
        )
        assert "Vikram" not in masked
        assert "R24EA004" not in masked
        assert "vikram.p@reva.edu.in" not in masked
        assert "9876543210" not in masked
        assert "[STUDENT]" in masked
        assert "[STUDENT_ID]" in masked

        msgs = mask_messages_for_llm(
            [{"role": "user", "content": raw}],
            student_name="Vikram Patel",
            srn="R24EA004",
            email="vikram.p@reva.edu.in",
        )
        assert "Vikram" not in msgs[0]["content"]
        assert pseudonymize_actor("R24EA004").startswith("STU_PSEUDO_")

        notice = get_dpdp_privacy_notice()
        assert "2023" in notice["statute"]
        assert notice["retention_days"] > 0

    def test_relative_models_dir_and_predictor(self):
        import platform_config
        from academic_recovery_predictor import AcademicRecoveryPredictor

        assert Path(DEFAULT_MODELS_DIR).exists()
        expected_rel = Path(platform_config.__file__).resolve().parent.parent.parent / "models"
        assert Path(DEFAULT_MODELS_DIR).resolve() == expected_rel
        # Verify source files contain zero hardcoded OS user directory strings
        src_text = Path(platform_config.__file__).read_text(encoding="utf-8")
        assert "sumit" not in src_text.lower()
        pred = AcademicRecoveryPredictor()
        res = pred.evaluate_student_trajectory(
            student_name="Test Student",
            current_attendance=72.0,
            ia1_marks=14.0,
            ia2_marks=15.0,
        )
        assert res["is_synthetic_simulation"] is True
        assert res["model_domain"] == "campus_heuristic_uci_adapter"
        assert 0.0 <= res["current_pass_prob"] <= 100.0
        assert 0.0 <= res["remedial_pass_prob"] <= 100.0
