"""Admin endpoints to create, list, and revoke integration API keys."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.security.authentication import authenticate_admin
from app.security.authorization import require_admin_role
from app.services.api_key_service import ApiKeyService

router = APIRouter(prefix="/api/v1/api-keys", tags=["api-keys"])


class CreateApiKeyRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    expires_at: Optional[datetime] = None
    notes: Optional[str] = Field(default=None, max_length=500)


@router.get("")
def list_api_keys(
    include_revoked: bool = False,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = ApiKeyService(db)
    items = [service.public_dict(row) for row in service.list_keys(include_revoked=include_revoked)]
    return {"items": items, "total": len(items)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_api_key(
    payload: CreateApiKeyRequest,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    expires_at = payload.expires_at
    if expires_at is not None:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="expires_at must be in the future")

    service = ApiKeyService(db)
    row, raw = service.create(
        name=payload.name,
        expires_at=expires_at,
        created_by=auth.get("subject"),
        notes=payload.notes,
    )
    db.commit()
    return service.public_dict(row, include_secret=raw)


@router.delete("/{key_id}")
def revoke_api_key(
    key_id: int,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = ApiKeyService(db)
    row = service.revoke(key_id)
    if not row:
        raise HTTPException(status_code=404, detail="API key not found")
    db.commit()
    return service.public_dict(row)
