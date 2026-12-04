"""Device ORM model."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, Enum, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.attendance import AttendanceRecord
    from app.models.device_command import DeviceCommand
    from app.models.raw_event import RawDeviceEvent


class DeviceStatus(str, enum.Enum):
    """Operational status of a biometric device."""

    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"
    DISABLED = "DISABLED"


class Device(Base):
    """Registered biometric attendance device."""

    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    serial_number: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    device_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    location_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    status: Mapped[DeviceStatus] = mapped_column(
        Enum(DeviceStatus, name="device_status", native_enum=False),
        nullable=False,
        default=DeviceStatus.UNKNOWN,
        server_default=DeviceStatus.UNKNOWN.value,
    )
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    firmware_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    protocol: Mapped[str] = mapped_column(String(64), nullable=False, default="adms", server_default="adms")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    # Monitoring counters / diagnostics
    last_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_attendance_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    total_punches_received: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    failed_request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_error_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    device_credential_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    attendance_records: Mapped[List["AttendanceRecord"]] = relationship(
        "AttendanceRecord",
        back_populates="device",
        cascade="all, delete-orphan",
    )
    raw_events: Mapped[List["RawDeviceEvent"]] = relationship(
        "RawDeviceEvent",
        back_populates="device",
        cascade="all, delete-orphan",
    )
    commands: Mapped[List["DeviceCommand"]] = relationship(
        "DeviceCommand",
        back_populates="device",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Device id={self.id} serial={self.serial_number!r} status={self.status}>"