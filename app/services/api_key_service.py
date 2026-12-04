"""Create, list, revoke, and validate managed API keys."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.api_key import ApiKey


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def generate_api_key() -> str:
    return f"bk_{secrets.token_urlsafe(32)}"


class ApiKeyService:
    def __init__(self, db: Session):
        self.db = db

    def list_keys(self, include_revoked: bool = False) -> list[ApiKey]:
        q = self.db.query(ApiKey).order_by(ApiKey.created_at.desc())
        if not include_revoked:
            q = q.filter(ApiKey.is_active.is_(True))
        return q.all()

    def get(self, key_id: int) -> Optional[ApiKey]:
        return self.db.get(ApiKey, key_id)

    def create(
        self,
        *,
        name: str,
        expires_at: Optional[datetime] = None,
        created_by: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> tuple[ApiKey, str]:
        raw = generate_api_key()
        expires = expires_at
        if expires is not None and expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)

        row = ApiKey(
            name=name.strip() or "unnamed",
            key_prefix=raw[:12],
            key_hash=hash_api_key(raw),
            expires_at=expires,
            is_active=True,
            created_by=created_by,
            notes=notes,
        )
        self.db.add(row)
        self.db.flush()
        self.db.refresh(row)
        return row, raw

    def revoke(self, key_id: int) -> Optional[ApiKey]:
        row = self.get(key_id)
        if not row:
            return None
        row.is_active = False
        row.revoked_at = datetime.now(timezone.utc)
        self.db.flush()
        return row

    def authenticate(self, raw_key: str) -> Optional[ApiKey]:
        """Return active, non-expired key matching the plaintext, or None."""
        if not raw_key:
            return None
        digest = hash_api_key(raw_key)
        row = self.db.query(ApiKey).filter(ApiKey.key_hash == digest).one_or_none()
        if not row or not row.is_active:
            return None
        if row.expires_at is not None:
            expires = row.expires_at
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires <= datetime.now(timezone.utc):
                return None
        row.last_used_at = datetime.now(timezone.utc)
        self.db.flush()
        return row

    @staticmethod
    def public_dict(row: ApiKey, *, include_secret: Optional[str] = None) -> dict:
        now = datetime.now(timezone.utc)
        expired = False
        if row.expires_at is not None:
            expires = row.expires_at
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            expired = expires <= now
        payload = {
            "id": row.id,
            "name": row.name,
            "key_prefix": row.key_prefix,
            "masked_key": f"{row.key_prefix}…",
            "expires_at": row.expires_at.isoformat() if row.expires_at else None,
            "is_active": row.is_active,
            "is_expired": expired,
            "created_by": row.created_by,
            "notes": row.notes,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
            "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
        }
        if include_secret:
            payload["api_key"] = include_secret
            payload["warning"] = "Copy now — the full key is shown only once."
        return payload
