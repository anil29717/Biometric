"""
ADMS / iClock protocol response builders.

Responses are plain text as expected by typical Push/ADMS firmware.
Do not return JSON to devices.
"""

from __future__ import annotations

from typing import List, Optional

from app.protocols.base import ProtocolResponse


def ok_response(count: Optional[int] = None) -> ProtocolResponse:
    """Acknowledge successful processing."""
    if count is None:
        body = "OK"
    else:
        body = f"OK: {count}"
    return ProtocolResponse(body=body, content_type="text/plain")


def handshake_options_response(serial_number: str) -> ProtocolResponse:
    """
    Return initial device configuration options.

    Values follow commonly published ADMS/Push option templates. Firmware may
    ignore unknown keys; verify against physical hardware before production use.
    """
    # Stamp=0 asks the device to upload attendance logs from the beginning.
    # Stamp=9999 made many firmwares skip ATTLOG push (server "already has" data).
    lines = [
        f"GET OPTION FROM: {serial_number}",
        "Stamp=0",
        "OpStamp=0",
        "PhotoStamp=0",
        "ErrorDelay=60",
        # Device polls getrequest this often (seconds). Keep short so heartbeats
        # and queued sync commands are picked up quickly.
        "Delay=5",
        "TransTimes=00:00;14:00",
        "TransInterval=1",
        "TransFlag=1111000000",
        "TimeZone=0",
        "Realtime=1",
        "Encrypt=0",
    ]
    return ProtocolResponse(body="\n".join(lines) + "\n", content_type="text/plain")


def no_command_response() -> ProtocolResponse:
    """Device poll response when no queued commands exist."""
    return ProtocolResponse(body="OK", content_type="text/plain")


def commands_response(protocol_commands: List[str]) -> ProtocolResponse:
    """
    Return queued commands for a device poll (getrequest).

    Typical format observed in community docs:
      C:<id>:<COMMAND TEXT>
    Multiple commands may be newline-separated.
    """
    if not protocol_commands:
        return no_command_response()
    body = "\n".join(protocol_commands) + "\n"
    return ProtocolResponse(body=body, content_type="text/plain")


def error_response(message: str = "ERROR", status_code: int = 400) -> ProtocolResponse:
    """Return a plain-text protocol error acknowledgement."""
    return ProtocolResponse(
        body=message,
        status_code=status_code,
        content_type="text/plain",
    )
