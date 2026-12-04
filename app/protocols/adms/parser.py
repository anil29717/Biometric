"""
ADMS / iClock attendance payload parser.

IMPORTANT:
- This parser implements commonly observed ZKTeco Push / ADMS ATTLOG text formats
  based on publicly documented community references for iClock-compatible devices.
- Payload formats vary by firmware. Hardware compatibility with ZKTeco K40 / K40 Pro
  remains PENDING until verified against a physical device.
- Devices do NOT send JSON; bodies are typically tab/space delimited plain text.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from app.protocols.base import NormalizedAttendance, ParseResult

# Common ATTLOG status -> punch type mapping observed in ZKTeco push protocol docs.
ATTLOG_STATUS_MAP = {
    "0": "CHECK_IN",
    "1": "CHECK_OUT",
    "2": "BREAK_OUT",
    "3": "BREAK_IN",
    "4": "OVERTIME_IN",
    "5": "OVERTIME_OUT",
    "255": "UNKNOWN",
}

# Common verify method codes observed in community ADMS references.
ATTLOG_VERIFY_MAP = {
    "0": "PASSWORD",
    "1": "FINGERPRINT",
    "2": "CARD",
    "3": "PASSWORD",
    "4": "CARD",
    "5": "FINGERPRINT",
    "15": "FACE",
    "25": "PALM",
}


DATETIME_PATTERNS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S%z",
    "%Y-%m-%dT%H:%M:%S%z",
)


def map_punch_type(status_code: str) -> str:
    return ATTLOG_STATUS_MAP.get(str(status_code).strip(), "UNKNOWN")


def map_verification_type(verify_code: str) -> str:
    return ATTLOG_VERIFY_MAP.get(str(verify_code).strip(), "UNKNOWN")


def parse_punch_datetime(value: str) -> Tuple[datetime, Optional[str]]:
    """
    Parse a device-provided timestamp string.

    Preserves timezone offset when present in the raw value.
    When no timezone is present, returns a naive datetime marked as
    device-local / unspecified (timezone=None) — never silently forced to UTC.
    """
    raw = value.strip()
    if not raw:
        raise ValueError("Empty punch datetime")

    # Normalize trailing Z to +00:00 for fromisoformat compatibility.
    candidate = raw.replace("Z", "+00:00") if raw.endswith("Z") else raw

    try:
        dt = datetime.fromisoformat(candidate)
        tz_label: Optional[str]
        if dt.tzinfo is not None:
            tz_label = dt.tzinfo.tzname(dt) or str(dt.utcoffset())
            return dt, tz_label
        return dt, None
    except ValueError:
        pass

    for pattern in DATETIME_PATTERNS:
        try:
            dt = datetime.strptime(raw, pattern)
            if dt.tzinfo is not None:
                return dt, dt.tzinfo.tzname(dt) or str(dt.utcoffset())
            return dt, None
        except ValueError:
            continue

    raise ValueError(f"Unrecognized punch datetime format: {raw!r}")


def _split_fields(line: str) -> List[str]:
    """Split an ATTLOG line on tabs or runs of whitespace."""
    if "\t" in line:
        return [part.strip() for part in line.split("\t")]
    return [part for part in re.split(r"\s+", line.strip()) if part]


def parse_attlog_line(serial_number: str, line: str) -> NormalizedAttendance:
    """
    Parse a single ATTLOG line.

    Common layout:
      PIN  DateTime  Status  Verify  [WorkCode] [Reserved...]
    """
    fields = _split_fields(line)
    if len(fields) < 2:
        raise ValueError(f"ATTLOG line has too few fields: {line!r}")

    employee_code = fields[0]
    punch_dt, punch_tz = parse_punch_datetime(fields[1])
    status_code = fields[2] if len(fields) > 2 else "0"
    verify_code = fields[3] if len(fields) > 3 else "1"
    work_code = fields[4] if len(fields) > 4 else None

    extra: Dict[str, str] = {}
    if work_code is not None:
        extra["work_code"] = work_code
    if len(fields) > 5:
        extra["reserved"] = " ".join(fields[5:])

    return NormalizedAttendance(
        device_serial=serial_number,
        employee_code=employee_code,
        punch_datetime=punch_dt,
        punch_type=map_punch_type(status_code),
        verification_type=map_verification_type(verify_code),
        source="BIOMETRIC_DEVICE",
        punch_timezone=punch_tz,
        raw_record=line,
        extra=extra,
    )


def parse_attlog_body(serial_number: str, raw_body: str) -> ParseResult:
    """Parse a full ATTLOG POST body into normalized attendance records."""
    result = ParseResult(table_name="ATTLOG")
    if not raw_body or not raw_body.strip():
        return result

    for line_no, raw_line in enumerate(raw_body.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        # Skip obvious header rows if a device firmware emits them.
        lower = line.lower()
        if lower.startswith("pin") and "time" in lower:
            continue
        try:
            record = parse_attlog_line(serial_number, line)
            result.attendance_records.append(record)
        except ValueError as exc:
            result.errors.append(f"line {line_no}: {exc}")

    return result


def parse_operlog_body(serial_number: str, raw_body: str) -> ParseResult:
    """
    Capture OPERLOG payloads without inventing undocumented field semantics.

    Records are preserved as metadata for auditing; attendance is not inferred.
    """
    return ParseResult(
        table_name="OPERLOG",
        metadata={
            "serial_number": serial_number,
            "line_count": len([ln for ln in raw_body.splitlines() if ln.strip()]),
            "raw_preview": raw_body[:2000],
        },
    )


class ADMSParser:
    """Protocol-specific parser for ADMS / iClock HTTP payloads."""

    def parse(
        self,
        serial_number: str,
        raw_body: str,
        query_params: Dict[str, str],
    ) -> ParseResult:
        table = (query_params.get("table") or query_params.get("Table") or "").upper()
        stamp = query_params.get("Stamp") or query_params.get("stamp")
        options = query_params.get("options") or query_params.get("Options")

        if options and options.lower() == "all":
            return ParseResult(is_handshake=True, stamp=stamp, metadata={"options": options})

        if not table and not (raw_body and raw_body.strip()):
            return ParseResult(is_heartbeat=True, stamp=stamp)

        if table in {"ATTLOG", "ATT"}:
            result = parse_attlog_body(serial_number, raw_body or "")
            result.stamp = stamp
            return result

        if table in {"OPERLOG", "OPLOG"}:
            result = parse_operlog_body(serial_number, raw_body or "")
            result.stamp = stamp
            return result

        # Unknown table: keep raw metadata, do not invent attendance.
        return ParseResult(
            table_name=table or None,
            stamp=stamp,
            metadata={"unhandled_table": table, "body_length": len(raw_body or "")},
        )
