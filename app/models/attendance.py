"""Attendance record ORM model."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.device import Device


class PunchType(str, enum.Enum):
    """Normalized punch / attendance event type."""

    CHECK_IN = "CHECK_IN"
    CHECK_OUT = "CHECK_OUT"
    BREAK_OUT = "BREAK_OUT"
    BREAK_IN = "BREAK_IN"
    OVERTIME_IN = "OVERTIME_IN"
    OVERTIME_OUT = "OVERTIME_OUT"
    UNKNOWN = "UNKNOWN"


class VerificationType(str, enum.Enum):
    """Normalized biometric / credential verification method."""

    PASSWORD = "PASSWORD"
    FINGERPRINT = "FINGERPRINT"
    CARD = "CARD"
    FACE = "FACE"
    PALM = "PALM"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class AttendanceRecord(Base):
    """Normalized attendance punch stored after protocol parsing."""

    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("deduplication_key", name="uq_attendance_deduplication_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    employee_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    punch_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    punch_timezone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    punch_type: Mapped[PunchType] = mapped_column(
        Enum(PunchType, name="punch_type", native_enum=False),
        nullable=False,
        default=PunchType.UNKNOWN,
        server_default=PunchType.UNKNOWN.value,
    )
    verification_type: Mapped[VerificationType] = mapped_column(
        Enum(VerificationType, name="verification_type", native_enum=False),
        nullable=False,
        default=VerificationType.UNKNOWN,
        server_default=VerificationType.UNKNOWN.value,
    )
    raw_record: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    normalized_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    external_record_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    deduplication_key: Mapped[str] = mapped_column(String(512), nullable=False, index=True)

    device: Mapped["Device"] = relationship("Device", back_populates="attendance_records")

    def __repr__(self) -> str:
        return (
            f"<AttendanceRecord id={self.id} employee={self.employee_code!r} "
            f"punch={self.punch_datetime}>"
        )