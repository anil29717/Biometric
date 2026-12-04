"""Raw device event ORM model for protocol debugging."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.device import Device


class ProcessingStatus(str, enum.Enum):
    """Processing outcome for a raw inbound device request."""

    RECEIVED = "RECEIVED"
    PROCESSED = "PROCESSED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    IGNORED = "IGNORED"


class RawDeviceEvent(Base):
    """Immutable capture of an inbound device HTTP request."""

    __tablename__ = "raw_device_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("devices.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    serial_number: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    request_method: Mapped[str] = mapped_column(String(16), nullable=False)
    request_path: Mapped[str] = mapped_column(String(512), nullable=False)
    query_string: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    headers: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    raw_payload: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        Enum(ProcessingStatus, name="processing_status", native_enum=False),
        nullable=False,
        default=ProcessingStatus.RECEIVED,
        server_default=ProcessingStatus.RECEIVED.value,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    response_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    device: Mapped[Optional["Device"]] = relationship("Device", back_populates="raw_events")

    def __repr__(self) -> str:
        return (
            f"<RawDeviceEvent id={self.id} method={self.request_method} "
            f"path={self.request_path!r} status={self.processing_status}>"
        )