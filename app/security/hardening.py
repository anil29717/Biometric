"""Production security checks and response headers."""

from __future__ import annotations

import logging
import re

from app.config import Settings

logger = logging.getLogger(__name__)

WEAK_PATTERNS = (
    "change_me",
    "changeme",
    "password",
    "secret",
    "admin123",
    "123456",
    "default",
)


def _is_weak(value: str, *, min_len: int = 24) -> bool:
    text = (value or "").strip()
    if len(text) < min_len:
        return True
    lower = text.lower()
    return any(token in lower for token in WEAK_PATTERNS)


def validate_production_settings(settings: Settings) -> None:
    """
    Refuse to start in production with insecure defaults.

    Raises RuntimeError when critical secrets are weak/missing.
    """
    if not settings.is_production:
        return

    problems: list[str] = []

    if not settings.auth_enabled:
        problems.append("AUTH_ENABLED must be true in production")

    if settings.debug:
        problems.append("DEBUG must be false in production")

    if _is_weak(settings.postgres_password, min_len=16):
        problems.append("POSTGRES_PASSWORD is weak or too short")

    if _is_weak(settings.api_key, min_len=24):
        problems.append("API_KEY is weak or too short")

    if _is_weak(settings.admin_password, min_len=12):
        problems.append("ADMIN_PASSWORD is weak or too short")

    if _is_weak(settings.jwt_secret_key, min_len=32):
        problems.append("JWT_SECRET_KEY is weak or too short")

    if _is_weak(settings.device_shared_secret, min_len=24):
        problems.append("DEVICE_SHARED_SECRET is weak or too short")

    if settings.admin_password == settings.api_key:
        problems.append("ADMIN_PASSWORD and API_KEY must be different")

    if settings.admin_username.strip().lower() in {"", "root", "test"}:
        problems.append("ADMIN_USERNAME is not suitable for production")

    if not settings.session_cookie_secure and not settings.allow_insecure_cookies:
        problems.append(
            "SESSION_COOKIE_SECURE must be true in production (or set ALLOW_INSECURE_COOKIES=true only behind TLS-terminating proxy you fully control)"
        )

    if problems:
        joined = "; ".join(problems)
        logger.error("Production security validation failed: %s", joined)
        raise RuntimeError(f"Insecure production configuration: {joined}")

    logger.info("Production security validation passed")


def security_headers() -> dict[str, str]:
    """Standard browser security headers for admin/API responses."""
    return {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
        "Cross-Origin-Opener-Policy": "same-origin",
        "X-XSS-Protection": "0",
    }


def looks_like_placeholder_env(value: str) -> bool:
    return bool(re.search(r"change_me|changeme|replace_me", value or "", re.I))
