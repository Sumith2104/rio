"""
Authentication & Access Control Router (/api/auth/*) — P0-7, P0-9.
"""

from fastapi import APIRouter, Depends, HTTPException, Request

from .deps import _extract_bearer_token, auth_service, get_current_user
from .schemas import LoginRequest, RefreshTokenRequest, SendOtpRequest, VerifyOtpRequest

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication & Access Control"])


@auth_router.post("/login")
def login_user(payload: LoginRequest, request: Request):
    """Authenticate via bcrypt password with rate limiting; issues access + refresh JWTs."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    res = auth_service.authenticate_user(
        payload.identifier,
        payload.password,
        role=payload.role,
        ip_address=client_ip,
    )
    if res.get("rate_limited"):
        raise HTTPException(status_code=429, detail=res.get("message", "Too many attempts."))
    if not res.get("authenticated"):
        raise HTTPException(status_code=401, detail=res.get("message", "Authentication failed."))
    return res


@auth_router.post("/send-otp")
def send_otp(payload: SendOtpRequest, request: Request):
    """Dispatch <=5-min HMAC-hashed OTP via native Python SMTP with rate limiting."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    res = auth_service.request_otp(payload.identifier, role=payload.role, ip_address=client_ip)
    if res.get("rate_limited"):
        raise HTTPException(status_code=429, detail=res.get("message", "Rate limit exceeded."))
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("message", "Failed to dispatch OTP."))
    return res


@auth_router.post("/verify-otp")
def verify_otp(payload: VerifyOtpRequest, request: Request):
    """Verify single-use OTP (<=5 attempts, <=5 min expiry) and issue short-lived access + refresh JWTs."""
    client_ip = request.client.host if request.client else "127.0.0.1"
    res = auth_service.verify_otp(payload.identifier, payload.otp, ip_address=client_ip)
    if not res.get("authenticated"):
        raise HTTPException(status_code=401, detail=res.get("message", "Invalid or expired verification code."))
    return res


@auth_router.post("/refresh")
def refresh_access_token(payload: RefreshTokenRequest):
    """Exchange a valid refresh JWT for a fresh short-lived access JWT."""
    try:
        return auth_service.refresh_access_token(payload.refresh_token)
    except Exception as exc:
        raise HTTPException(status_code=401, detail=str(exc))


@auth_router.get("/me")
def get_current_user_profile(current_user: dict = Depends(get_current_user)):
    """Validate Bearer/query access JWT and return verified claims."""
    return {"status": "success", "user": current_user}


@auth_router.post("/logout")
def logout_user(request: Request):
    """Record logout event in immutable audit logs using verified caller identity when available."""
    actor_id = "ANONYMOUS"
    actor_role = "user"
    raw_token = _extract_bearer_token(request)
    if raw_token:
        try:
            claims = auth_service.decode_access_token(raw_token, expected_type="access")
            actor_id = claims.get("user_id") or claims.get("entity_id") or actor_id
            actor_role = claims.get("role") or actor_role
        except Exception:
            pass
    auth_service.log_audit_event(
        actor_id=actor_id,
        actor_role=actor_role,
        action="USER_LOGOUT",
        resource="auth",
        status="SUCCESS",
    )
    return {"status": "success", "message": "Successfully logged out."}
