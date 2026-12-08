"""API authentication helpers: API key, Bearer JWT, and session cookie."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Optional

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)

SESSION_COOKIE_NAME = "biometric_session"


class TokenPayload(BaseModel):
    sub: str
    exp: datetime
    role: str = "admin"


def hash_secret(value: str) -> str:
    """Hash a secret using bcrypt."""
    return pwd_context.hash(value)


def verify_secret(plain: str, hashed: Optional[str]) -> bool:
    """Verify a plain secret against a bcrypt hash."""
    if not hashed:
        return False
    return pwd_context.verify(plain, hashed)


def create_access_token(
    subject: str,
    settings: Settings,
    role: str = "admin",
    expires_minutes: Optional[int] = None,
) -> str:
    """Create a signed JWT access token used for Bearer auth and session cookies."""
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.jwt_expire_minutes
    )
    payload = {"sub": subject, "exp": expire, "role": role}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> TokenPayload:
    """Decode and validate a JWT access token."""
    try:
        data = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return TokenPayload(**data)
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc


def session_cookie_kwargs(settings: Settings) -> dict:
    """Common Set-Cookie options for the admin session."""
    samesite = settings.cookie_samesite
    secure = settings.session_cookie_secure or settings.is_production
    # Browsers require Secure when SameSite=None (cross-origin SPA on S3/CDN).
    if samesite == "none":
        secure = True
    return {
        "key": settings.session_cookie_name,
        "httponly": True,
        "samesite": samesite,
        "secure": secure,
        "max_age": settings.jwt_expire_minutes * 60,
        "path": "/",
    }


async def authenticate_admin(
    request: Request,
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)],
    x_api_key: Annotated[Optional[str], Header(alias="X-API-Key")] = None,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> dict:
    """
    Authenticate admin/HRMS callers via:

    1. X-API-Key header (managed DB keys, then env API_KEY fallback)
    2. Authorization: Bearer <jwt>
    3. HttpOnly session cookie from admin login UI

    Development mode may disable authentication when AUTH_ENABLED=false,
    but any valid API key / JWT / session is still honored when present.
    """
    if x_api_key:
        if x_api_key == settings.api_key:
            return {"auth_type": "api_key", "subject": "env_api_key", "role": "admin"}
        from app.services.api_key_service import ApiKeyService

        managed = ApiKeyService(db).authenticate(x_api_key)
        if managed:
            db.commit()
            return {
                "auth_type": "api_key",
                "subject": f"api_key:{managed.id}:{managed.name}",
                "role": "admin",
                "api_key_id": managed.id,
            }

    if credentials and credentials.scheme.lower() == "bearer":
        payload = decode_access_token(credentials.credentials, settings)
        return {
            "auth_type": "jwt",
            "subject": payload.sub,
            "role": payload.role,
        }

    cookie_token = request.cookies.get(settings.session_cookie_name)
    if cookie_token:
        payload = decode_access_token(cookie_token, settings)
        return {
            "auth_type": "session",
            "subject": payload.sub,
            "role": payload.role,
        }

    if not settings.auth_enabled and settings.is_development:
        return {"auth_type": "disabled", "subject": "dev", "role": "admin"}

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Login, provide X-API-Key, or Bearer token.",
        headers={"WWW-Authenticate": "Bearer"},
    )


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_minutes: int
    username: str
    role: str = "admin"


class SessionUser(BaseModel):
    username: str
    role: str
    auth_type: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str
