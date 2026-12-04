"""Attendance query REST APIs for HRMS integration."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.attendance import AttendanceListResponse, AttendanceRead
from app.security.authentication import authenticate_admin
from app.security.authorization import require_admin_role
from app.services.attendance_service import AttendanceService

router = APIRouter(prefix="/api/v1/attendance", tags=["attendance"])


def _to_read(record) -> AttendanceRead:
    data = AttendanceRead.model_validate(record)
    if record.device:
        data.device_serial = record.device.serial_number
        data.location_name = record.device.location_name
    return data


@router.get("", response_model=AttendanceListResponse)
def list_attendance(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    employee_code: Optional[str] = None,
    device_id: Optional[int] = None,
    location_name: Optional[str] = None,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = AttendanceService(db)
    items, total = service.query_records(
        page=page,
        page_size=page_size,
        start_date=start_date,
        end_date=end_date,
        employee_code=employee_code,
        device_id=device_id,
        location_name=location_name,
    )
    return AttendanceListResponse(
        items=[_to_read(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/device/{device_id}", response_model=AttendanceListResponse)
def attendance_by_device(
    device_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = AttendanceService(db)
    items, total = service.query_records(
        page=page,
        page_size=page_size,
        start_date=start_date,
        end_date=end_date,
        device_id=device_id,
    )
    return AttendanceListResponse(
        items=[_to_read(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/employee/{employee_code}", response_model=AttendanceListResponse)
def attendance_by_employee(
    employee_code: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = AttendanceService(db)
    items, total = service.query_records(
        page=page,
        page_size=page_size,
        start_date=start_date,
        end_date=end_date,
        employee_code=employee_code,
    )
    return AttendanceListResponse(
        items=[_to_read(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{record_id}", response_model=AttendanceRead)
def get_attendance(
    record_id: int,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    service = AttendanceService(db)
    record = service.get_by_id(record_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found")
    return _to_read(record)