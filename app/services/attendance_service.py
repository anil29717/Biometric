"""Attendance ingestion, deduplication, and query service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import Select, and_, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session, joinedload

from app.models.attendance import AttendanceRecord, PunchType, VerificationType
from app.models.device import Device
from app.protocols.base import NormalizedAttendance


def build_deduplication_key(
    device_serial: str,
    employee_code: str,
    punch_datetime: datetime,
    punch_type: str,
    verification_type: str,
) -> str:
    """Stable unique key to suppress duplicate device retransmissions."""
    # Preserve original clock value; include tz offset when present.
    if punch_datetime.tzinfo is not None:
        dt_part = punch_datetime.isoformat()
    else:
        dt_part = punch_datetime.strftime("%Y-%m-%dT%H:%M:%S")
    return "|".join(
        [
            device_serial.strip(),
            employee_code.strip(),
            dt_part,
            punch_type,
            verification_type,
        ]
    )


def _ensure_aware_for_storage(dt: datetime) -> datetime:
    """
    Store timestamps in timestamptz columns.

    If the device provided a timezone, keep it.
    If the device provided a naive local timestamp, store it as UTC-tagged
    wall-clock ONLY as a storage convenience while recording punch_timezone=None
    so consumers know the original offset was unspecified.
    """
    if dt.tzinfo is not None:
        return dt
    return dt.replace(tzinfo=timezone.utc)


class AttendanceService:
    """Normalize and persist attendance punches."""

    def __init__(self, db: Session):
        self.db = db

    def ingest_records(
        self,
        device: Device,
        records: List[NormalizedAttendance],
    ) -> Tuple[int, int]:
        """
        Insert attendance records with deduplication.

        Returns (created_count, duplicate_count).
        """
        created = 0
        duplicates = 0

        for record in records:
            punch_type = self._safe_punch_type(record.punch_type)
            verification_type = self._safe_verification(record.verification_type)
            dedupe_key = build_deduplication_key(
                device_serial=record.device_serial,
                employee_code=record.employee_code,
                punch_datetime=record.punch_datetime,
                punch_type=punch_type.value,
                verification_type=verification_type.value,
            )
            normalized = record.to_json()
            values = {
                "device_id": device.id,
                "employee_code": record.employee_code,
                "punch_datetime": _ensure_aware_for_storage(record.punch_datetime),
                "punch_timezone": record.punch_timezone,
                "punch_type": punch_type,
                "verification_type": verification_type,
                "raw_record": record.raw_record,
                "normalized_json": normalized,
                "external_record_id": record.external_record_id,
                "deduplication_key": dedupe_key,
            }

            dialect = self.db.bind.dialect.name if self.db.bind is not None else "postgresql"
            insert_fn = sqlite_insert if dialect == "sqlite" else pg_insert
            stmt = (
                insert_fn(AttendanceRecord)
                .values(**values)
                .on_conflict_do_nothing(index_elements=["deduplication_key"])
            )
            if dialect == "sqlite":
                # SQLite may not support RETURNING on older versions; check existence.
                existing = self.db.scalar(
                    select(AttendanceRecord.id).where(
                        AttendanceRecord.deduplication_key == dedupe_key
                    )
                )
                if existing is not None:
                    duplicates += 1
                    continue
                self.db.execute(stmt)
                created += 1
            else:
                result = self.db.execute(stmt.returning(AttendanceRecord.id)).scalar_one_or_none()
                if result is None:
                    duplicates += 1
                else:
                    created += 1

        self.db.flush()
        return created, duplicates

    @staticmethod
    def _safe_punch_type(value: str) -> PunchType:
        try:
            return PunchType(value)
        except ValueError:
            return PunchType.UNKNOWN

    @staticmethod
    def _safe_verification(value: str) -> VerificationType:
        try:
            return VerificationType(value)
        except ValueError:
            return VerificationType.UNKNOWN

    def get_by_id(self, record_id: int) -> Optional[AttendanceRecord]:
        return self.db.scalar(
            select(AttendanceRecord)
            .options(joinedload(AttendanceRecord.device))
            .where(AttendanceRecord.id == record_id)
        )

    def query_records(
        self,
        *,
        page: int = 1,
        page_size: int = 50,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        employee_code: Optional[str] = None,
        device_id: Optional[int] = None,
        location_name: Optional[str] = None,
        received_after: Optional[datetime] = None,
        order_by_received: bool = False,
    ) -> Tuple[List[AttendanceRecord], int]:
        filters = []
        if start_date:
            filters.append(AttendanceRecord.punch_datetime >= start_date)
        if end_date:
            filters.append(AttendanceRecord.punch_datetime <= end_date)
        if employee_code:
            filters.append(AttendanceRecord.employee_code == employee_code)
        if device_id:
            filters.append(AttendanceRecord.device_id == device_id)
        if received_after:
            filters.append(AttendanceRecord.received_at >= received_after)

        stmt: Select = (
            select(AttendanceRecord)
            .options(joinedload(AttendanceRecord.device))
            .join(Device, AttendanceRecord.device_id == Device.id)
        )
        count_stmt = select(func.count()).select_from(AttendanceRecord).join(
            Device, AttendanceRecord.device_id == Device.id
        )

        if location_name:
            filters.append(Device.location_name == location_name)

        if filters:
            clause = and_(*filters)
            stmt = stmt.where(clause)
            count_stmt = count_stmt.where(clause)

        order_col = (
            AttendanceRecord.received_at.desc()
            if order_by_received
            else AttendanceRecord.punch_datetime.desc()
        )

        total = self.db.scalar(count_stmt) or 0
        items = list(
            self.db.scalars(
                stmt.order_by(order_col)
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).unique().all()
        )
        return items, total