"""Admin login / logout / session endpoints."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.security.authentication import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    SessionUser,
    authenticate_admin,
    create_access_token,
    session_cookie_kwargs,
)
from app.security.authorization import require_admin_role
from app.services.admin_service import AdminService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

# Simple sliding-window login throttle (per client IP).
_login_attempts: dict[str, deque[float]] = defaultdict(deque)


def _enforce_login_rate_limit(request: Request, settings: Settings) -> None:
    if not settings.rate_limit_enabled:
        return
    # Format: "10/minute"
    raw = (settings.login_rate_limit or "10/minute").strip().lower()
    try:
        count_str, period = raw.split("/", 1)
        limit = max(1, int(count_str))
    except ValueError:
        limit, period = 10, "minute"
    window = 60.0 if "minute" in period else 1.0
    if "hour" in period:
        window = 3600.0

    client = request.client.host if request.client else "unknown"
    now = time.time()
    bucket = _login_attempts[client]
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
        )
    bucket.append(now)


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """
    Authenticate seeded admin user and establish a browser session cookie.

    Also returns a Bearer token for non-browser clients.
    """
    _enforce_login_rate_limit(request, settings)

    service = AdminService(db)
    service.ensure_seed_admin(settings)
    user = service.authenticate(payload.username, payload.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token(subject=user.username, settings=settings, role=user.role)
    db.commit()

    cookie = session_cookie_kwargs(settings)
    response.set_cookie(value=token, **cookie)
    response.headers["Cache-Control"] = "no-store"

    return LoginResponse(
        access_token=token,
        expires_minutes=settings.jwt_expire_minutes,
        username=user.username,
        role=user.role,
    )


@router.post("/logout")
def logout(response: Response, settings: Settings = Depends(get_settings)):
    cookie = session_cookie_kwargs(settings)
    response.delete_cookie(
        key=cookie["key"],
        path=cookie["path"],
        samesite=cookie["samesite"],
        secure=cookie["secure"],
    )
    response.headers["Cache-Control"] = "no-store"
    return {"status": "logged_out"}


@router.get("/me", response_model=SessionUser)
def me(auth=Depends(authenticate_admin)):
    return SessionUser(
        username=auth.get("subject", "unknown"),
        role=auth.get("role", "admin"),
        auth_type=auth.get("auth_type", "unknown"),
    )


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    """
    Change the logged-in admin password.

    Requires current password. Session/API-key auth with admin role only.
    Does not accept API-key-only callers without an admin subject when possible;
    subject must resolve to an admin username.
    """
    require_admin_role(auth)
    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password and confirmation do not match",
        )
    if auth.get("auth_type") == "api_key":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Change password with an admin login session, not an API key",
        )
    username = (auth.get("subject") or "").strip()
    if not username or username == "dev":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot change password for this session",
        )
    service = AdminService(db)
    try:
        service.change_password(
            username=username,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"status": "password_changed"}
