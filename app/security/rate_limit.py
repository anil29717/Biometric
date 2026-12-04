"""Shared SlowAPI limiter instance."""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import get_settings

_settings = get_settings()

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[_settings.rate_limit_default] if _settings.rate_limit_enabled else [],
    enabled=_settings.rate_limit_enabled,
)
