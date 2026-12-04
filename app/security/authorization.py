"""Authorization helpers and header filtering."""

from __future__ import annotations

from typing import Any, Dict, Mapping

from fastapi import HTTPException, status

from app.config import Settings


def require_admin_role(auth_context: Mapping[str, Any]) -> None:
    """Ensure the caller has an admin role."""
    if auth_context.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required",
        )


def filter_sensitive_headers(
    headers: Mapping[str, str],
    settings: Settings,
) -> Dict[str, str]:
    """
    Return a copy of headers with sensitive values redacted.

    Used when persisting raw_device_events for debugging.
    """
    sensitive = {name.lower() for name in settings.sensitive_header_names}
    filtered: Dict[str, str] = {}
    for key, value in headers.items():
        if key.lower() in sensitive:
            filtered[key] = "[REDACTED]"
        else:
            filtered[key] = value
    return filtered


def verify_device_credential(
    provided_secret: str | None,
    device_credential_hash: str | None,
    shared_secret: str,
) -> bool:
    """
    Validate optional device credential.

    Serial number alone is never treated as authentication.
    Devices may present X-Device-Secret matching either the global shared
    secret or a per-device credential. When no per-device hash is configured
    and AUTH is development-disabled paths, callers decide policy separately.
    """
    from app.security.authentication import verify_secret

    if not provided_secret:
        return False
    if provided_secret == shared_secret:
        return True
    if device_credential_hash and verify_secret(provided_secret, device_credential_hash):
        return True
    return False