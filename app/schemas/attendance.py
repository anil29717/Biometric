"""Pydantic schemas for attendance APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict

from app.models.attendance import PunchType, VerificationType


class AttendanceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: int
    employee_code: str
    punch_datetime: datetime
    punch_timezone: Optional[str] = None
    punch_type: PunchType
    verification_type: VerificationType
    raw_record: Optional[str] = None
    normalized_json: Optional[Dict[str, Any]] = None
    received_at: datetime
    external_record_id: Optional[str] = None
    deduplication_key: str
    device_serial: Optional[str] = None
    location_name: Optional[str] = None


class AttendanceListResponse(BaseModel):
    items: List[AttendanceRead]
    total: int
    page: int
    page_size: int