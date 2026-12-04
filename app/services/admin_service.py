"""Admin user seeding and credential verification."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models.admin_user import AdminUser
from app.security.authentication import hash_secret, verify_secret

logger = logging.getLogger(__name__)


class AdminService:
    def __init__(self, db: Session):
        self.db = db

    def get_by_username(self, username: str) -> Optional[AdminUser]:
        return self.db.scalar(select(AdminUser).where(AdminUser.username == username))

    def ensure_seed_admin(self, settings: Settings) -> AdminUser:
        """
        Create the default admin from env if missing.

        When ADMIN_FORCE_PASSWORD_SYNC=true, update the existing admin password
        from ADMIN_PASSWORD (useful after bootstrap on a server).
        """
        existing = self.get_by_username(settings.admin_username)
        if existing:
            if settings.admin_force_password_sync:
                existing.password_hash = hash_secret(settings.admin_password)
                existing.is_active = True
                existing.role = "admin"
                self.db.commit()
                self.db.refresh(existing)
                logger.warning(
                    "Admin password synced from ADMIN_PASSWORD for username=%s "
                    "(ADMIN_FORCE_PASSWORD_SYNC=true). Set it back to false after login.",
                    existing.username,
                )
            return existing

        admin = AdminUser(
            username=settings.admin_username.strip(),
            password_hash=hash_secret(settings.admin_password),
            display_name="Administrator",
            role="admin",
            is_active=True,
        )
        self.db.add(admin)
        self.db.commit()
        self.db.refresh(admin)
        logger.info("Seeded admin user username=%s", admin.username)
        return admin

    def authenticate(self, username: str, password: str) -> Optional[AdminUser]:
        user = self.get_by_username(username.strip())
        if not user or not user.is_active:
            return None
        if not verify_secret(password, user.password_hash):
            return None
        user.last_login_at = datetime.now(timezone.utc)
        self.db.flush()
        return user
