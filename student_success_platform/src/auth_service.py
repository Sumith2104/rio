"""
=============================================================================
AUTHENTICATION & AUDIT LOGGING SERVICE (Hardened — P0-6, P0-7, P0-9, P1-13)
=============================================================================
Provides:
  1. Role-based Authentication (student, faculty, admin) with bcrypt + login rate limit.
  2. Fail-closed JWT_SECRET_KEY enforcement from environment (no hardcoded secret).
  3. Short-lived access JWT (30 min) + refresh token (7 days) with type verification.
  4. Persistent SQLite HMAC-SHA256 hashed OTPs (<=5 min TTL, max 5 attempts,
     single-use eviction, per-identifier rate limiting) dispatched via Python smtplib.
  5. Parameterized SQL audit logging (`audit_logs`, `data_change_log`, `ai_call_log`).
=============================================================================
"""

import hashlib
import hmac
import logging
import os
import secrets
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import bcrypt
import jwt
from dotenv import load_dotenv

current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Load .env cleanly before validating JWT_SECRET_KEY
_ROOT_ENV = Path(__file__).resolve().parent.parent.parent / ".env"
if _ROOT_ENV.exists():
    load_dotenv(_ROOT_ENV)

from fluxbase_client import FluxbaseClient  # noqa: E402
from local_state_store import state_store  # noqa: E402
from platform_config import (  # noqa: E402
    ACCESS_TOKEN_EXPIRE_MINUTES,
    LOGIN_RATE_LIMIT_MAX,
    LOGIN_RATE_LIMIT_WINDOW_SEC,
    OTP_MAX_ATTEMPTS,
    OTP_RATE_LIMIT_MAX,
    OTP_RATE_LIMIT_WINDOW_SEC,
    OTP_TTL_SECONDS,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from python_mailer import send_email_smtp  # noqa: E402
from vector_db_manager import VectorDBManager  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

_LEGACY_INSECURE_SECRET = "reva-smart-campus-jwt-secret-key-2026-sumith-u-r24ea807"
JWT_ALGORITHM = "HS256"


def get_jwt_secret() -> str:
    """Fail closed if JWT_SECRET_KEY is missing, weak (<32 chars), or matches legacy leak."""
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if not secret or len(secret) < 32 or secret == _LEGACY_INSECURE_SECRET:
        raise RuntimeError(
            "FATAL SECURITY CONFIG: JWT_SECRET_KEY environment variable is missing, "
            "shorter than 32 characters, or uses the deprecated hardcoded secret. Set JWT_SECRET_KEY."
        )
    return secret


class AuthService:
    """Hardened Auth and Auditing manager."""

    def __init__(self):
        self.jwt_secret = get_jwt_secret()
        self.flux_db = FluxbaseClient()
        self.vdb = VectorDBManager(host="localhost", port=8001)
        self.audit_collection = "system_audit_logs"
        self.state = state_store

    # -------------------------------------------------------------------------
    # Password & OTP Hashing Utilities
    # -------------------------------------------------------------------------
    @staticmethod
    def hash_password(password: str) -> str:
        salt = bcrypt.gensalt(rounds=12)
        return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        try:
            return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
        except Exception as e:
            logger.error(f"Password verification error: {e}")
            return False

    def _hash_otp(self, user_id: str, otp: str) -> str:
        msg = f"{user_id.lower()}:{otp.strip()}".encode("utf-8")
        return hmac.new(self.jwt_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()

    # -------------------------------------------------------------------------
    # JWT Token Operations (Short Access + Refresh)
    # -------------------------------------------------------------------------
    def create_access_token(self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        to_encode = data.copy()
        now = datetime.now(timezone.utc)
        expire = now + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
        to_encode.update({
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
            "iss": "reva-smart-campus-platform",
            "jti": str(uuid.uuid4()),
            "token_type": "access",
        })
        encoded = jwt.encode(to_encode, self.jwt_secret, algorithm=JWT_ALGORITHM)
        return encoded.decode("utf-8") if isinstance(encoded, bytes) else encoded

    def create_refresh_token(self, data: Dict[str, Any]) -> str:
        now = datetime.now(timezone.utc)
        expire = now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        claims = {
            "sub": data.get("sub") or data.get("user_id"),
            "user_id": data.get("user_id"),
            "role": data.get("role"),
            "entity_id": data.get("entity_id"),
            "email": data.get("email"),
            "display_name": data.get("display_name"),
            "department": data.get("department"),
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
            "iss": "reva-smart-campus-platform",
            "jti": str(uuid.uuid4()),
            "token_type": "refresh",
        }
        encoded = jwt.encode(claims, self.jwt_secret, algorithm=JWT_ALGORITHM)
        return encoded.decode("utf-8") if isinstance(encoded, bytes) else encoded

    def decode_access_token(self, token: str, expected_type: str = "access") -> Dict[str, Any]:
        try:
            if isinstance(token, bytes):
                token = token.decode("utf-8")
            payload = jwt.decode(token, self.jwt_secret, algorithms=[JWT_ALGORITHM])
            if expected_type and payload.get("token_type", "access") != expected_type:
                raise ValueError(f"Invalid token_type '{payload.get('token_type')}'; expected '{expected_type}'.")
            return payload
        except jwt.ExpiredSignatureError:
            raise ValueError("Token signature has expired. Please refresh or log in again.")
        except Exception as e:
            raise ValueError(f"Invalid token: {e}")

    def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        claims = self.decode_access_token(refresh_token, expected_type="refresh")
        access_claims = {
            "sub": claims["sub"],
            "user_id": claims["user_id"],
            "role": claims["role"],
            "entity_id": claims["entity_id"],
            "email": claims.get("email"),
            "display_name": claims.get("display_name"),
            "department": claims.get("department", "School of Computing & IT"),
        }
        return {
            "access_token": self.create_access_token(access_claims),
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    # -------------------------------------------------------------------------
    # User Lookup (Parameterized SQL — zero f-string interpolation)
    # -------------------------------------------------------------------------
    def _normalize_identifier_candidates(self, identifier: str) -> Dict[str, str]:
        clean = identifier.strip()
        alias_map = {
            "sumith.u@reva.edu.in": "sumithu.dev@gmail.com",
            "student.profile@reva.edu.in": "sumithu.dev@gmail.com",
            "student.ontrack@reva.edu.in": "sumithu.dev@gmail.com",
            "student.lowrisk@reva.edu.in": "sumithu.dev@gmail.com",
            "student.atrisk@reva.edu.in": "vikram.p@reva.edu.in",
            "student.highrisk@reva.edu.in": "vikram.p@reva.edu.in",
            "faculty.lead@reva.edu.in": "ramesh.kumar@reva.edu.in",
            "faculty.advisor@reva.edu.in": "ramesh.kumar@reva.edu.in",
            "faculty.mentor@reva.edu.in": "ananya.s@reva.edu.in",
        }
        if clean.lower() in alias_map:
            clean = alias_map[clean.lower()]

        alt_user_id = clean
        alt_entity_id = clean
        if clean.upper().startswith("STU-"):
            num = clean.upper().replace("STU-", "")
            alt_user_id = f"usr_{num.lower()}"
            alt_entity_id = f"r24ea{num.lower()}"
        elif clean.upper().startswith("FAC"):
            fac_code = clean.upper().replace("FAC-", "").replace("FAC_", "").replace("FAC", "")
            if fac_code:
                alt_entity_id = f"FAC_AIML_{fac_code}" if fac_code.isdigit() else clean

        return {"primary": clean, "alt_user": alt_user_id, "alt_entity": alt_entity_id}

    def find_user(self, identifier: str, role: Optional[str] = None) -> Optional[Dict[str, Any]]:
        c = self._normalize_identifier_candidates(identifier)
        params: Dict[str, Any] = {
            "id": c["primary"],
            "alt_user": c["alt_user"],
            "alt_entity": c["alt_entity"],
        }
        if role and role.strip():
            params["role"] = role.strip().lower()
            sql = """
            SELECT user_id, email, hashed_password, role, entity_id, display_name, department, is_active
            FROM platform_users
            WHERE (LOWER(email) = LOWER(:id)
               OR LOWER(user_id) IN (LOWER(:id), LOWER(:alt_user))
               OR LOWER(entity_id) IN (LOWER(:id), LOWER(:alt_entity)))
              AND LOWER(role) = :role
            LIMIT 1;
            """
            res = self.flux_db.execute_safe(sql, params)
            rows = res.get("rows", [])
            if rows:
                return rows[0]

        sql_any = """
        SELECT user_id, email, hashed_password, role, entity_id, display_name, department, is_active
        FROM platform_users
        WHERE LOWER(email) = LOWER(:id)
           OR LOWER(user_id) IN (LOWER(:id), LOWER(:alt_user))
           OR LOWER(entity_id) IN (LOWER(:id), LOWER(:alt_entity))
        LIMIT 1;
        """
        res = self.flux_db.execute_safe(sql_any, params)
        rows = res.get("rows", [])
        return rows[0] if rows else None

    # -------------------------------------------------------------------------
    # Password Authentication (with Rate Limiting)
    # -------------------------------------------------------------------------
    def authenticate_user(
        self,
        identifier: str,
        password: str,
        role: Optional[str] = None,
        ip_address: str = "127.0.0.1",
    ) -> Dict[str, Any]:
        rl_key = f"login_fail:{identifier.strip().lower()}:{ip_address}"
        if not self.state.check_and_record_rate_limit(
            rl_key, LOGIN_RATE_LIMIT_MAX, LOGIN_RATE_LIMIT_WINDOW_SEC, record_hit=False
        ):
            return {
                "authenticated": False,
                "rate_limited": True,
                "message": "Too many failed login attempts. Please wait 5 minutes before retrying.",
            }

        user = self.find_user(identifier, role=role)
        if not user:
            self.state.record_rate_hit(rl_key, LOGIN_RATE_LIMIT_WINDOW_SEC)
            self.log_audit_event(
                actor_id=identifier,
                actor_role="anonymous",
                action="USER_LOGIN_FAILED",
                resource="auth",
                resource_id=identifier,
                ip_address=ip_address,
                status="FAILED",
                detail={"error": "User account does not exist"},
            )
            return {"authenticated": False, "message": "Invalid email/username or password."}

        if role and role.strip().lower() != user["role"].lower():
            self.state.record_rate_hit(rl_key, LOGIN_RATE_LIMIT_WINDOW_SEC)
            return {
                "authenticated": False,
                "message": f"Role mismatch: account registered as {user['role'].upper()}.",
            }

        if not user.get("is_active", True):
            return {"authenticated": False, "message": "Account deactivated. Contact IT helpdesk."}

        if not self.verify_password(password, user["hashed_password"]):
            self.state.record_rate_hit(rl_key, LOGIN_RATE_LIMIT_WINDOW_SEC)
            self.log_audit_event(
                actor_id=user["user_id"],
                actor_role=user["role"],
                action="USER_LOGIN_FAILED",
                resource="auth",
                resource_id=user["entity_id"],
                ip_address=ip_address,
                status="FAILED",
                detail={"error": "Incorrect password provided"},
            )
            return {"authenticated": False, "message": "Invalid email/username or password."}

        return self._issue_session_response(user, method="PASSWORD_BCRYPT", ip_address=ip_address)

    def _issue_session_response(self, user: Dict[str, Any], method: str, ip_address: str) -> Dict[str, Any]:
        token_claims = {
            "sub": user["user_id"],
            "user_id": user["user_id"],
            "role": user["role"],
            "entity_id": user["entity_id"],
            "email": user["email"],
            "display_name": user["display_name"],
            "department": user.get("department", "School of Computing & IT"),
        }
        access_token = self.create_access_token(token_claims)
        refresh_token = self.create_refresh_token(token_claims)

        self.log_audit_event(
            actor_id=user["user_id"],
            actor_role=user["role"],
            action="USER_LOGIN_SUCCESS",
            resource="auth",
            resource_id=user["entity_id"],
            ip_address=ip_address,
            status="SUCCESS",
            detail={"method": method, "department": user.get("department")},
        )

        return {
            "authenticated": True,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "token_type": "bearer",
            "user": {
                "user_id": user["user_id"],
                "email": user["email"],
                "role": user["role"],
                "entity_id": user["entity_id"],
                "display_name": user["display_name"],
                "department": user.get("department"),
            },
        }

    # -------------------------------------------------------------------------
    # Hardened SMTP OTP Authentication (Python smtplib, DB-backed HMAC OTP)
    # -------------------------------------------------------------------------
    def request_otp(
        self,
        identifier: str,
        role: Optional[str] = None,
        ip_address: str = "127.0.0.1",
    ) -> Dict[str, Any]:
        rl_key = f"otp_req:{identifier.strip().lower()}"
        if not self.state.check_and_record_rate_limit(rl_key, OTP_RATE_LIMIT_MAX, OTP_RATE_LIMIT_WINDOW_SEC, record_hit=True):
            return {
                "success": False,
                "rate_limited": True,
                "message": "OTP request rate limit exceeded. Please wait 5 minutes before requesting another code.",
            }

        user = self.find_user(identifier, role=role)
        if not user:
            self.log_audit_event(
                actor_id=identifier,
                actor_role="anonymous",
                action="OTP_REQUEST_FAILED",
                resource="auth",
                resource_id=identifier,
                ip_address=ip_address,
                status="FAILED",
                detail={"error": "User identifier not recognized"},
            )
            return {
                "success": False,
                "message": f"Account '{identifier}' was not found.",
            }

        if not user.get("is_active", True):
            return {"success": False, "message": "Account deactivated."}

        if role and role.strip().lower() != user["role"].lower():
            return {
                "success": False,
                "message": f"Role mismatch: registered as {user['role'].upper()}, not {role.upper()}.",
            }

        otp = f"{secrets.randbelow(900000) + 100000}"
        expires_at = time.time() + OTP_TTL_SECONDS
        otp_hmac = self._hash_otp(user["user_id"], otp)

        keys = [k for k in (user.get("email"), user.get("entity_id"), user.get("user_id")) if k]
        self.state.save_otp(keys, user, otp_hmac, expires_at)

        mail_res = send_email_smtp(
            to_email=user["email"],
            email_type="otp",
            params={
                "otp": otp,
                "name": user["display_name"],
                "entityId": user.get("entity_id", ""),
            },
        )

        self.log_audit_event(
            actor_id=user["user_id"],
            actor_role=user["role"],
            action="OTP_DISPATCHED",
            resource="auth",
            resource_id=user["entity_id"],
            ip_address=ip_address,
            status="SUCCESS",
            detail={"transport": mail_res.get("transport")},
        )

        email_parts = user["email"].split("@")
        masked_email = user["email"]
        if len(email_parts) == 2 and len(email_parts[0]) > 2:
            u = email_parts[0]
            masked_email = f"{u[0]}***{u[-1]}@{email_parts[1]}"

        resp: Dict[str, Any] = {
            "success": True,
            "message": f"Verification code dispatched via SMTP to {masked_email}",
            "masked_email": masked_email,
            "entity_id": user["entity_id"],
            "role": user["role"],
            "expires_in": OTP_TTL_SECONDS,
            "transport": mail_res.get("transport"),
            "preview_url": mail_res.get("previewUrl"),
        }
        if os.getenv("PACD_EXPOSE_DEV_OTP", "false").lower() == "true":
            resp["dev_otp"] = otp
        return resp

    def verify_otp(
        self,
        identifier: str,
        otp: str,
        ip_address: str = "127.0.0.1",
    ) -> Dict[str, Any]:
        clean_key = identifier.strip().lower()
        user = self.find_user(clean_key)
        otp_data = None
        keys: list[str] = []
        if user:
            keys = [k for k in (user.get("email"), user.get("entity_id"), user.get("user_id")) if k]
            for k in keys:
                otp_data = self.state.get_otp(k)
                if otp_data:
                    break
        if not otp_data:
            otp_data = self.state.get_otp(clean_key)

        if not otp_data:
            self.log_audit_event(
                actor_id=identifier,
                actor_role="anonymous",
                action="USER_LOGIN_FAILED",
                resource="auth",
                resource_id=identifier,
                ip_address=ip_address,
                status="FAILED",
                detail={"error": "No active OTP or session expired"},
            )
            return {
                "authenticated": False,
                "message": "No active verification code found. Please request a new code.",
            }

        stored_user = otp_data["user"]
        all_keys = [k for k in (stored_user.get("email"), stored_user.get("entity_id"), stored_user.get("user_id"), clean_key) if k]

        if time.time() > otp_data["expires_at"]:
            self.state.delete_otp(all_keys)
            return {
                "authenticated": False,
                "message": "Verification code expired (5 min limit). Request a new code.",
            }

        if otp_data["attempts"] >= OTP_MAX_ATTEMPTS:
            self.state.delete_otp(all_keys)
            return {
                "authenticated": False,
                "message": "Maximum OTP verification attempts exceeded. Code invalidated.",
            }

        candidate_hmac = self._hash_otp(stored_user["user_id"], otp)
        if not hmac.compare_digest(candidate_hmac, otp_data["otp_hmac"]):
            attempts = self.state.increment_otp_attempts(all_keys)
            if attempts >= OTP_MAX_ATTEMPTS:
                self.state.delete_otp(all_keys)
            self.log_audit_event(
                actor_id=stored_user["user_id"],
                actor_role=stored_user["role"],
                action="USER_LOGIN_FAILED",
                resource="auth",
                resource_id=stored_user["entity_id"],
                ip_address=ip_address,
                status="FAILED",
                detail={"error": "Incorrect OTP code", "attempts": attempts},
            )
            return {
                "authenticated": False,
                "message": "Invalid verification code.",
            }

        # Single-use eviction immediately on verification
        self.state.delete_otp(all_keys)
        return self._issue_session_response(stored_user, method="PYTHON_SMTP_OTP", ip_address=ip_address)

    # -------------------------------------------------------------------------
    # Audit Logging System (Parameterized SQL + ChromaDB Vector Audit)
    # -------------------------------------------------------------------------
    def log_audit_event(
        self,
        actor_id: str,
        actor_role: str,
        action: str,
        resource: str,
        resource_id: Optional[str] = None,
        ip_address: str = "127.0.0.1",
        status: str = "SUCCESS",
        detail: Optional[Dict[str, Any]] = None,
    ) -> None:
        sql = """
        INSERT INTO audit_logs (actor_id, actor_role, action, resource, resource_id, ip_address, status, detail)
        VALUES (:actor_id, :actor_role, :action, :resource, :resource_id, :ip_address, :status, :detail);
        """
        try:
            self.flux_db.execute_safe(sql, {
                "actor_id": actor_id or "ANONYMOUS",
                "actor_role": actor_role or "guest",
                "action": action or "EVENT",
                "resource": resource or "system",
                "resource_id": resource_id or "",
                "ip_address": ip_address or "127.0.0.1",
                "status": status or "SUCCESS",
                "detail": detail or {},
            })
        except Exception as e:
            logger.warning(f"Could not write audit log to Fluxbase DB: {e}")

        try:
            log_id = f"AUD_{int(time.time()*1000)}_{uuid.uuid4().hex[:6]}"
            now_iso = datetime.now(timezone.utc).isoformat()
            log_narrative = (
                f"Audit Event: {action} by [{actor_role}] '{actor_id}' on {resource} "
                f"(ID: {resource_id or ''}). Status: {status}."
            )
            self.vdb.add_documents(
                collection_name=self.audit_collection,
                documents=[log_narrative],
                metadatas=[{
                    "actor_id": str(actor_id or "ANONYMOUS"),
                    "actor_role": str(actor_role or "guest"),
                    "action": str(action or "EVENT"),
                    "resource": str(resource or "system"),
                    "status": str(status or "SUCCESS"),
                    "timestamp": now_iso,
                }],
                ids=[log_id],
            )
        except Exception as e:
            logger.warning(f"Could not index audit log in ChromaDB: {e}")

    def log_data_change(
        self,
        actor_id: str,
        table_name: str,
        record_id: str,
        action_type: str,
        old_values: Optional[Dict[str, Any]] = None,
        new_values: Optional[Dict[str, Any]] = None,
        change_reason: str = "Automated Academic Processing",
    ) -> None:
        sql = """
        INSERT INTO data_change_log (actor_id, table_name, record_id, action_type, old_values, new_values, change_reason)
        VALUES (:actor_id, :table_name, :record_id, :action_type, :old_values, :new_values, :change_reason);
        """
        try:
            self.flux_db.execute_safe(sql, {
                "actor_id": actor_id or "SYSTEM",
                "table_name": table_name or "",
                "record_id": record_id or "",
                "action_type": action_type or "UPDATE",
                "old_values": old_values or {},
                "new_values": new_values or {},
                "change_reason": change_reason,
            })
        except Exception as e:
            logger.warning(f"Could not write data change log: {e}")

    def log_ai_call(
        self,
        actor_id: str,
        task_type: str,
        model_id: str,
        prompt_summary: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        latency_ms: int = 0,
        status: str = "SUCCESS",
    ) -> None:
        sql = """
        INSERT INTO ai_call_log (actor_id, task_type, model_id, prompt_summary, input_tokens, output_tokens, latency_ms, status)
        VALUES (:actor_id, :task_type, :model_id, :prompt_summary, :input_tokens, :output_tokens, :latency_ms, :status);
        """
        try:
            self.flux_db.execute_safe(sql, {
                "actor_id": actor_id or "ANONYMOUS",
                "task_type": task_type or "RAG",
                "model_id": model_id or "CLOUD_LLM",
                "prompt_summary": prompt_summary[:250],
                "input_tokens": int(input_tokens),
                "output_tokens": int(output_tokens),
                "latency_ms": int(latency_ms),
                "status": status,
            })
        except Exception as e:
            logger.warning(f"Could not write AI call log: {e}")

    def get_recent_audit_logs(self, limit: int = 25) -> list:
        safe_limit = max(1, min(int(limit), 100))
        sql = "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT :limit;"
        res = self.flux_db.execute_safe(sql, {"limit": safe_limit})
        return res.get("rows", [])

    def get_recent_data_changes(self, limit: int = 25) -> list:
        safe_limit = max(1, min(int(limit), 100))
        sql = "SELECT * FROM data_change_log ORDER BY created_at DESC LIMIT :limit;"
        res = self.flux_db.execute_safe(sql, {"limit": safe_limit})
        return res.get("rows", [])

    def get_ops_metrics(self, limit: int = 200) -> Dict[str, Any]:
        """Compute live AI Ops telemetry from `ai_call_log` (Feature F7)."""
        safe_limit = max(1, min(int(limit), 500))
        sql = (
            "SELECT task_type, model_id, input_tokens, output_tokens, latency_ms, status, created_at "
            "FROM ai_call_log ORDER BY created_at DESC LIMIT :limit;"
        )
        try:
            res = self.flux_db.execute_safe(sql, {"limit": safe_limit})
            rows = res.get("rows", []) or []
        except Exception as e:
            logger.warning(f"Could not read ai_call_log ops metrics: {e}")
            return {
                "status": "db_unavailable",
                "total_calls": 0,
                "avg_latency_ms": 0.0,
                "p95_latency_ms": 0.0,
                "provider_counts": {"bedrock": 0, "flux": 0, "local_fallback": 0, "other": 0},
                "fallback_rate_pct": 0.0,
                "guard_reject_rate_pct": 0.0,
                "estimated_total_cost_usd": 0.0,
                "estimated_cost_per_call_usd": 0.0,
                "recent_tasks": [],
            }

        if not rows:
            return {
                "status": "no_telemetry_yet",
                "total_calls": 0,
                "avg_latency_ms": 0.0,
                "p95_latency_ms": 0.0,
                "provider_counts": {"bedrock": 0, "flux": 0, "local_fallback": 0, "other": 0},
                "fallback_rate_pct": 0.0,
                "guard_reject_rate_pct": 0.0,
                "estimated_total_cost_usd": 0.0,
                "estimated_cost_per_call_usd": 0.0,
                "recent_tasks": [],
            }

        latencies = []
        provider_counts = {"bedrock": 0, "flux": 0, "local_fallback": 0, "other": 0}
        fallback_calls = 0
        guard_reject_calls = 0
        total_cost_usd = 0.0

        for row in rows:
            model = str(row.get("model_id") or "").lower()
            status_val = str(row.get("status") or "").upper()
            in_tok = max(0, int(row.get("input_tokens") or 0))
            out_tok = max(0, int(row.get("output_tokens") or 0))
            lat_ms = max(0.0, float(row.get("latency_ms") or 0.0))
            latencies.append(lat_ms)

            if "local" in model or "fallback" in status_val:
                if "local" in model:
                    provider_counts["local_fallback"] += 1
                    fallback_calls += 1
                    row_cost = 0.0
                else:
                    provider_counts["flux" if "flux" in model else "other"] += 1
                    fallback_calls += 1
                    row_cost = ((in_tok + out_tok) / 1000.0) * 0.0005 if "flux" in model else 0.0
            elif "claude" in model or "bedrock" in model or "anthropic" in model:
                provider_counts["bedrock"] += 1
                row_cost = (in_tok / 1000.0) * 0.003 + (out_tok / 1000.0) * 0.015
            elif "flux" in model:
                provider_counts["flux"] += 1
                fallback_calls += 1
                row_cost = ((in_tok + out_tok) / 1000.0) * 0.0005
            else:
                provider_counts["other"] += 1
                row_cost = 0.0

            total_cost_usd += row_cost
            if any(tok in status_val for tok in ("REJECT", "GUARD_FAIL", "BLOCKED")):
                guard_reject_calls += 1

        total = len(rows)
        lat_sorted = sorted(latencies)
        p95_idx = min(len(lat_sorted) - 1, max(0, int(round(0.95 * (len(lat_sorted) - 1)))))
        return {
            "status": "ok",
            "total_calls": total,
            "avg_latency_ms": round(sum(latencies) / total, 1),
            "p95_latency_ms": round(lat_sorted[p95_idx], 1),
            "provider_counts": provider_counts,
            "fallback_rate_pct": round((fallback_calls / total) * 100.0, 2),
            "guard_reject_rate_pct": round((guard_reject_calls / total) * 100.0, 2),
            "estimated_total_cost_usd": round(total_cost_usd, 6),
            "estimated_cost_per_call_usd": round(total_cost_usd / total, 6),
            "pricing_assumptions_usd_per_1k": {
                "bedrock_input": 0.003,
                "bedrock_output": 0.015,
                "flux": 0.0005,
                "local_fallback": 0.0,
            },
            "recent_tasks": [
                {
                    "task_type": r.get("task_type"),
                    "model_id": r.get("model_id"),
                    "latency_ms": r.get("latency_ms"),
                    "status": r.get("status"),
                }
                for r in rows[:10]
            ],
        }
