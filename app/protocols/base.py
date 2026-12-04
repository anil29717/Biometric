"""Abstract protocol interfaces for biometric device communication."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class NormalizedAttendance:
    """Internal normalized attendance representation after protocol parsing."""

    device_serial: str
    employee_code: str
    punch_datetime: datetime
    punch_type: str
    verification_type: str
    source: str = "BIOMETRIC_DEVICE"
    punch_timezone: Optional[str] = None
    raw_record: Optional[str] = None
    external_record_id: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "device_serial": self.device_serial,
            "employee_code": self.employee_code,
            "punch_datetime": self.punch_datetime.isoformat(),
            "punch_type": self.punch_type,
            "verification_type": self.verification_type,
            "source": self.source,
        }
        if self.punch_timezone:
            payload["punch_timezone"] = self.punch_timezone
        if self.external_record_id:
            payload["external_record_id"] = self.external_record_id
        if self.extra:
            payload["extra"] = self.extra
        return payload


@dataclass
class ProtocolResponse:
    """Protocol-native HTTP response (often plain text, not JSON)."""

    body: str
    status_code: int = 200
    content_type: str = "text/plain"
    headers: Dict[str, str] = field(default_factory=dict)


@dataclass
class ParseResult:
    """Result of parsing an inbound device request."""

    attendance_records: List[NormalizedAttendance] = field(default_factory=list)
    is_heartbeat: bool = False
    is_handshake: bool = False
    table_name: Optional[str] = None
    stamp: Optional[str] = None
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class DeviceProtocol(ABC):
    """Base class for device protocol adapters."""

    name: str = "base"

    @abstractmethod
    def supported_command_types(self) -> List[str]:
        """Return command types this protocol can deliver to devices."""

    @abstractmethod
    def build_command(self, command_type: str, payload: Optional[Dict[str, Any]] = None) -> str:
        """Build a protocol-native command string for device delivery."""

    @abstractmethod
    def parse_attendance_payload(
        self,
        serial_number: str,
        raw_body: str,
        query_params: Dict[str, str],
    ) -> ParseResult:
        """Parse a raw attendance payload into normalized records."""
