"""API schemas package."""

from app.schemas.attendance import AttendanceListResponse, AttendanceRead
from app.schemas.device import (
    DeviceCommandCreate,
    DeviceCommandRead,
    DeviceCreate,
    DeviceListResponse,
    DeviceLogRead,
    DeviceRead,
    DeviceStatusRead,
    DeviceUpdate,
)

__all__ = [
    "AttendanceListResponse",
    "AttendanceRead",
    "DeviceCommandCreate",
    "DeviceCommandRead",
    "DeviceCreate",
    "DeviceListResponse",
    "DeviceLogRead",
    "DeviceRead",
    "DeviceStatusRead",
    "DeviceUpdate",
]