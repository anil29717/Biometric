"""
HRMS / external integration endpoints.

1) POST /api/v1/integrations/devices  — register a biometric device serial
2) GET  /api/v1/integrations/punches  — pull normalized punch records

Auth: session cookie (admin UI), Bearer JWT, or X-API-Key.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.attendance import AttendanceListResponse, AttendanceRead
from app.schemas.device import DeviceCreate, DeviceRead
from app.security.authentication import authenticate_admin
from app.security.authorization import require_admin_role
from app.services.attendance_service import AttendanceService
from app.services.device_service import DeviceService

router = APIRouter(prefix="/api/v1/integrations", tags=["integrations"])


def _to_attendance_read(record) -> AttendanceRead:
    data = AttendanceRead.model_validate(record)
    if record.device:
        data.device_serial = record.device.serial_number
        data.location_name = record.device.location_name
    return data


def _resolve_device_id(
    db: Session,
    settings: Settings,
    device_id: Optional[int],
    device_serial: Optional[str],
) -> Optional[int]:
    if device_id:
        return device_id
    if not device_serial:
        return None
    device = DeviceService(db, settings).get_by_serial(device_serial.strip())
    if not device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device serial not found: {device_serial}",
        )
    return device.id


@router.post(
    "/devices",
    response_model=DeviceRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add biometric device (serial number)",
)
def add_biometric_device(
    payload: DeviceCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    """Register a biometric attendance device by serial number."""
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


@router.get(
    "/punches/live",
    response_model=AttendanceListResponse,
    summary="Live punches recently received from devices",
)
def live_punch_records(
    page_size: int = Query(30, ge=1, le=100),
    live_minutes: int = Query(60, ge=1, le=1440),
    device_serial: Optional[str] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    """Return punches received in the last N minutes (auto-refresh friendly)."""
    require_admin_role(auth)
    received_after = datetime.now(timezone.utc) - timedelta(minutes=live_minutes)
    resolved_device_id = _resolve_device_id(db, settings, None, device_serial)
    service = AttendanceService(db)
    items, total = service.query_records(
        page=1,
        page_size=page_size,
        device_id=resolved_device_id,
        received_after=received_after,
        order_by_received=True,
    )
    return AttendanceListResponse(
        items=[_to_attendance_read(item) for item in items],
        total=total,
        page=1,
        page_size=page_size,
    )


@router.get(
    "/punches",
    response_model=AttendanceListResponse,
    summary="Pull all stored biometric punch records",
)
def pull_punch_records(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    employee_code: Optional[str] = None,
    device_id: Optional[int] = None,
    device_serial: Optional[str] = None,
    location_name: Optional[str] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    """
    Pull normalized attendance punches for HRMS sync / full history.

    Optional filters: start_date, end_date, employee_code, device_id,
    device_serial, location_name, page, page_size.
    """
    require_admin_role(auth)
    resolved_device_id = _resolve_device_id(db, settings, device_id, device_serial)
    service = AttendanceService(db)
    items, total = service.query_records(
        page=page,
        page_size=page_size,
        start_date=start_date,
        end_date=end_date,
        employee_code=employee_code,
        device_id=resolved_device_id,
        location_name=location_name,
    )
    return AttendanceListResponse(
        items=[_to_attendance_read(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )
