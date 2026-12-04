"""Pydantic schemas for device APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.device import DeviceStatus
from app.models.device_command import CommandStatus


class DeviceCreate(BaseModel):
    serial_number: str = Field(..., min_length=1, max_length=128)
    device_name: Optional[str] = Field(None, max_length=255)
    model: Optional[str] = Field(None, max_length=128)
    location_name: Optional[str] = Field(None, max_length=255)
    firmware_version: Optional[str] = Field(None, max_length=128)
    protocol: str = Field(default="adms", max_length=64)
    is_active: bool = True
    device_credential: Optional[str] = Field(
        None,
        description="Optional per-device shared secret; stored hashed, never returned.",
    )
    notes: Optional[str] = None


class DeviceUpdate(BaseModel):
    device_name: Optional[str] = Field(None, max_length=255)
    model: Optional[str] = Field(None, max_length=128)
    location_name: Optional[str] = Field(None, max_length=255)
    firmware_version: Optional[str] = Field(None, max_length=128)
    is_active: Optional[bool] = None
    device_credential: Optional[str] = None
    notes: Optional[str] = None


class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    serial_number: str
    device_name: Optional[str] = None
    model: Optional[str] = None
    location_name: Optional[str] = None
    status: DeviceStatus
    last_seen_at: Optional[datetime] = None
    registered_at: datetime
    firmware_version: Optional[str] = None
    protocol: str
    is_active: bool
    last_heartbeat_at: Optional[datetime] = None
    last_attendance_sync_at: Optional[datetime] = None
    total_punches_received: int
    failed_request_count: int
    last_error_message: Optional[str] = None
    last_error_at: Optional[datetime] = None
    notes: Optional[str] = None


class DeviceStatusRead(BaseModel):
    device_id: int
    serial_number: str
    status: DeviceStatus
    is_active: bool
    online: bool
    last_seen_at: Optional[datetime] = None
    last_heartbeat_at: Optional[datetime] = None
    last_attendance_sync_at: Optional[datetime] = None
    total_punches_received: int
    failed_request_count: int
    last_error_message: Optional[str] = None
    last_error_at: Optional[datetime] = None
    online_timeout_seconds: int


class DeviceLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: Optional[int] = None
    serial_number: Optional[str] = None
    request_method: str
    request_path: str
    query_string: Optional[str] = None
    headers: Optional[Dict[str, Any]] = None
    raw_payload: Optional[str] = None
    received_at: datetime
    processing_status: str
    error_message: Optional[str] = None
    response_body: Optional[str] = None


class DeviceCommandCreate(BaseModel):
    command_type: str = Field(..., min_length=1, max_length=64)
    command_payload: Optional[Dict[str, Any]] = None


class DeviceCommandRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: int
    command_type: str
    command_payload: Optional[Dict[str, Any]] = None
    protocol_command: Optional[str] = None
    status: CommandStatus
    created_at: datetime
    delivered_at: Optional[datetime] = None
    acknowledged_at: Optional[datetime] = None
    response_payload: Optional[str] = None
    error_message: Optional[str] = None


class DeviceListResponse(BaseModel):
    items: List[DeviceRead]
    total: int
    page: int
    page_size: int