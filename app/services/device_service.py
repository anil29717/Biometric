"""Device registration and monitoring service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models.device import Device, DeviceStatus
from app.models.raw_event import ProcessingStatus, RawDeviceEvent
from app.security.authentication import hash_secret


class DeviceService:
    """Business logic for biometric devices."""

    def __init__(self, db: Session, settings: Settings):
        self.db = db
        self.settings = settings

    def list_devices(
        self,
        page: int = 1,
        page_size: int = 50,
        location_name: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> Tuple[List[Device], int]:
        query = select(Device)
        count_query = select(func.count()).select_from(Device)
        if location_name:
            query = query.where(Device.location_name == location_name)
            count_query = count_query.where(Device.location_name == location_name)
        if is_active is not None:
            query = query.where(Device.is_active.is_(is_active))
            count_query = count_query.where(Device.is_active.is_(is_active))

        total = self.db.scalar(count_query) or 0
        items = list(
            self.db.scalars(
                query.order_by(Device.id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        for device in items:
            self.refresh_online_status(device, persist=False)
        self.db.flush()
        return items, total

    def get_by_id(self, device_id: int) -> Optional[Device]:
        device = self.db.get(Device, device_id)
        if device:
            self.refresh_online_status(device)
        return device

    def get_by_serial(self, serial_number: str) -> Optional[Device]:
        return self.db.scalar(
            select(Device).where(Device.serial_number == serial_number)
        )

    def create_device(
        self,
        *,
        serial_number: str,
        device_name: Optional[str] = None,
        model: Optional[str] = None,
        location_name: Optional[str] = None,
        firmware_version: Optional[str] = None,
        protocol: str = "adms",
        is_active: bool = True,
        device_credential: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Device:
        existing = self.get_by_serial(serial_number)
        if existing:
            raise ValueError(f"Device with serial_number={serial_number!r} already exists")

        device = Device(
            serial_number=serial_number.strip(),
            device_name=device_name,
            model=model,
            location_name=location_name,
            firmware_version=firmware_version,
            protocol=protocol,
            is_active=is_active,
            status=DeviceStatus.UNKNOWN,
            notes=notes,
            device_credential_hash=hash_secret(device_credential) if device_credential else None,
        )
        self.db.add(device)
        self.db.flush()
        return device

    def update_device(self, device: Device, **fields) -> Device:
        credential = fields.pop("device_credential", None)
        for key, value in fields.items():
            if key == "is_active":
                if value is not None:
                    device.is_active = bool(value)
                continue
            if value is not None and hasattr(device, key):
                setattr(device, key, value)
        if credential:
            device.device_credential_hash = hash_secret(credential)
        self.db.flush()
        return device

    def delete_device(self, device: Device) -> None:
        """Permanently remove a device and cascaded related rows."""
        self.db.delete(device)
        self.db.flush()

    def get_or_auto_register(self, serial_number: str) -> Device:
        """
        Return an existing device or auto-register an unknown serial.

        Auto-registered devices start active with UNKNOWN status so field
        devices can come online before an admin assigns location metadata.
        Identity is always serial-based, never source IP.
        """
        device = self.get_by_serial(serial_number)
        if device:
            return device
        device = Device(
            serial_number=serial_number.strip(),
            device_name=f"Auto-{serial_number.strip()}",
            protocol="adms",
            status=DeviceStatus.UNKNOWN,
            is_active=True,
            notes="Auto-registered on first ADMS contact. Review and update metadata.",
        )
        self.db.add(device)
        self.db.flush()
        return device

    def refresh_online_status(self, device: Device, persist: bool = True) -> bool:
        """
        Resolve display status for a device.

        ADMS is device-push: the cloud cannot dial the terminal. We therefore do
        NOT auto-flip to OFFLINE on a timeout (that looked like "our side" killed
        the device). Once the device has contacted us, status stays ONLINE while
        active; use last_seen_at to judge freshness. OFFLINE is only via disable.
        """
        if not device.is_active:
            device.status = DeviceStatus.DISABLED
            if persist:
                self.db.flush()
            return False

        if not device.last_seen_at:
            device.status = DeviceStatus.UNKNOWN
            if persist:
                self.db.flush()
            return False

        # Keep ONLINE after first successful /iclock contact (no timeout flap).
        device.status = DeviceStatus.ONLINE
        if persist:
            self.db.flush()
        return True

    def touch_heartbeat(self, device: Device) -> None:
        now = datetime.now(timezone.utc)
        device.last_seen_at = now
        device.last_heartbeat_at = now
        device.status = DeviceStatus.ONLINE
        self.db.flush()

    def touch_attendance_sync(self, device: Device, punches_added: int) -> None:
        now = datetime.now(timezone.utc)
        device.last_seen_at = now
        device.last_attendance_sync_at = now
        device.total_punches_received = (device.total_punches_received or 0) + punches_added
        device.status = DeviceStatus.ONLINE
        self.db.flush()

    def record_failure(self, device: Device, message: str) -> None:
        device.failed_request_count = (device.failed_request_count or 0) + 1
        device.last_error_message = message[:2000]
        device.last_error_at = datetime.now(timezone.utc)
        self.db.flush()

    def create_raw_event(
        self,
        *,
        device_id: Optional[int],
        serial_number: Optional[str],
        request_method: str,
        request_path: str,
        query_string: Optional[str],
        headers: Optional[dict],
        raw_payload: Optional[str],
    ) -> RawDeviceEvent:
        event = RawDeviceEvent(
            device_id=device_id,
            serial_number=serial_number,
            request_method=request_method,
            request_path=request_path,
            query_string=query_string,
            headers=headers,
            raw_payload=raw_payload,
            processing_status=ProcessingStatus.RECEIVED,
        )
        self.db.add(event)
        self.db.flush()
        return event

    def finalize_raw_event(
        self,
        event: RawDeviceEvent,
        status: ProcessingStatus,
        error_message: Optional[str] = None,
        response_body: Optional[str] = None,
    ) -> None:
        event.processing_status = status
        event.error_message = error_message
        event.response_body = response_body
        self.db.flush()

    def list_logs(
        self,
        device_id: int,
        page: int = 1,
        page_size: int = 50,
    ) -> Tuple[List[RawDeviceEvent], int]:
        filters = RawDeviceEvent.device_id == device_id
        total = self.db.scalar(select(func.count()).select_from(RawDeviceEvent).where(filters)) or 0
        items = list(
            self.db.scalars(
                select(RawDeviceEvent)
                .where(filters)
                .order_by(RawDeviceEvent.received_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return items, total

    def build_status(self, device: Device) -> dict:
        online = self.refresh_online_status(device)
        return {
            "device_id": device.id,
            "serial_number": device.serial_number,
            "status": device.status,
            "is_active": device.is_active,
            "online": online,
            "last_seen_at": device.last_seen_at,
            "last_heartbeat_at": device.last_heartbeat_at,
            "last_attendance_sync_at": device.last_attendance_sync_at,
            "total_punches_received": device.total_punches_received,
            "failed_request_count": device.failed_request_count,
            "last_error_message": device.last_error_message,
            "last_error_at": device.last_error_at,
            "online_timeout_seconds": self.settings.device_online_timeout_seconds,
        }