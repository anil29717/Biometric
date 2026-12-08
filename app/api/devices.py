"""Device management REST APIs."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.device import (
    DeviceCreate,
    DeviceListResponse,
    DeviceLogRead,
    DeviceRead,
    DeviceStatusRead,
    DeviceUpdate,
)
from app.security.authentication import authenticate_admin
from app.security.authorization import require_admin_role
from app.services.device_service import DeviceService

router = APIRouter(prefix="/api/v1/devices", tags=["devices"])


@router.get("", response_model=DeviceListResponse)
def list_devices(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    location_name: Optional[str] = None,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = DeviceService(db, settings)
    items, total = service.list_devices(
        page=page,
        page_size=page_size,
        location_name=location_name,
        is_active=is_active,
    )
    db.commit()
    return DeviceListResponse(
        items=[DeviceRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=DeviceRead, status_code=status.HTTP_201_CREATED)
def create_device(
    payload: DeviceCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = DeviceService(db, settings)
    try:
        device = service.create_device(**payload.model_dump())
        db.commit()
        db.refresh(device)
        return DeviceRead.model_validate(device)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/{device_id}", response_model=DeviceRead)
def get_device(
    device_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = DeviceService(db, settings)
    device = service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    db.commit()
    return DeviceRead.model_validate(device)


@router.patch("/{device_id}", response_model=DeviceRead)
def update_device(
    device_id: int,
    payload: DeviceUpdate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = DeviceService(db, settings)
    device = service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    service.update_device(device, **payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(device)
    return DeviceRead.model_validate(device)


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(
    device_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    """Permanently delete a device (admin session required). Cascades related rows."""
    require_admin_role(auth)
    service = DeviceService(db, settings)
    device = service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    service.delete_device(device)
    db.commit()
    return None


@router.get("/{device_id}/status", response_model=DeviceStatusRead)
def get_device_status(
    device_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = DeviceService(db, settings)
    device = service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    payload = service.build_status(device)
    db.commit()
    return DeviceStatusRead(**payload)


@router.get("/{device_id}/logs", response_model=list[DeviceLogRead])
def get_device_logs(
    device_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = DeviceService(db, settings)
    device = service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    items, _total = service.list_logs(device_id, page=page, page_size=page_size)
    return [
        DeviceLogRead(
            id=item.id,
            device_id=item.device_id,
            serial_number=item.serial_number,
            request_method=item.request_method,
            request_path=item.request_path,
            query_string=item.query_string,
            headers=item.headers,
            raw_payload=item.raw_payload,
            received_at=item.received_at,
            processing_status=item.processing_status.value,
            error_message=item.error_message,
            response_body=item.response_body,
        )
        for item in items
    ]