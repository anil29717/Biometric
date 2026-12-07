"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the biometric attendance server."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "biometric-attendance-server"
    app_env: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    # Public URL devices should use (e.g. https://attendance.example.com). Empty = detect from request.
    public_server_url: str = ""
    # Only mark OFFLINE after this long with no successful /iclock contact.
    # Keep generous vs device Delay (~30s) so brief network blips don't flap status.
    device_online_timeout_seconds: int = 1800
    max_request_body_bytes: int = 1_048_576

    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "biometric"
    postgres_user: str = "biometric"
    postgres_password: str = "change_me"
    database_url: str = (
        "postgresql+psycopg2://biometric:change_me@db:5432/biometric"
    )

    auth_enabled: bool = True
    api_key: str = "change_me_api_key"
    admin_username: str = "admin"
    admin_password: str = "change_me_admin_password"
    # If true, startup updates the seeded admin password hash from ADMIN_PASSWORD
    admin_force_password_sync: bool = False
    jwt_secret_key: str = "change_me_jwt_secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    session_cookie_name: str = "biometric_session"
    # Set true behind HTTPS in production; false for local HTTP admin UI
    session_cookie_secure: bool = False
    # lax | strict | none — use none when SPA is on another origin (S3/CDN)
    session_cookie_samesite: str = "lax"
    # Escape hatch only when TLS terminates in front of the app
    allow_insecure_cookies: bool = False
    # Disable Swagger/OpenAPI in production by default
    docs_enabled: bool = True

    device_shared_secret: str = "change_me_device_shared_secret"

    rate_limit_enabled: bool = True
    rate_limit_default: str = "120/minute"
    login_rate_limit: str = "10/minute"

    # Comma-separated SPA origins (e.g. https://app.example.com,https://xxx.cloudfront.net)
    cors_origins: str = ""

    sensitive_header_names: List[str] = Field(
        default_factory=lambda: [
            "authorization",
            "x-api-key",
            "x-device-secret",
            "cookie",
            "set-cookie",
            "proxy-authorization",
        ]
    )

    @field_validator("app_env")
    @classmethod
    def normalize_env(cls, value: str) -> str:
        return value.lower().strip()

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env in {"development", "dev", "local", "test"}

    @property
    def cors_origin_list(self) -> List[str]:
        if not self.cors_origins.strip():
            return []
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def cookie_samesite(self) -> str:
        """Normalize SameSite; force none when CORS SPA origins are configured."""
        value = (self.session_cookie_samesite or "lax").strip().lower()
        if self.cors_origin_list and value == "lax":
            return "none"
        if value not in {"lax", "strict", "none"}:
            return "lax"
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
