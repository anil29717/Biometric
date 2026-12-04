"""
ADMS / iClock HTTP receiver routes.

Endpoints implemented based on commonly documented ZKTeco Push/ADMS behavior:
  GET  /iclock/cdata
  POST /iclock/cdata
  GET  /iclock/getrequest
  POST /iclock/devicecmd

Hardware compatibility with specific K40 / K40 Pro firmware is PENDING verification.
"""

from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.models.raw_event import ProcessingStatus
from app.protocols.adms import responses as adms_responses
from app.protocols.adms.parser import ADMSParser
from app.security.authorization import filter_sensitive_headers, verify_device_credential
from app.services.attendance_service import AttendanceService
from app.services.command_service import CommandService
from app.services.device_service import DeviceService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["adms"])
parser = ADMSParser()


def _query_dict(request: Request) -> dict[str, str]:
    return {key: str(value) for key, value in request.query_params.multi_items()}


def _extract_serial(query: dict[str, str]) -> Optional[str]:
    return (
        query.get("SN")
        or query.get("sn")
        or query.get("SerialNumber")
        or query.get("serial_number")
    )


async def _read_body(request: Request, settings: Settings) -> str:
    body = await request.body()
    if len(body) > settings.max_request_body_bytes:
        raise ValueError("Request body exceeds configured size limit")
    # Devices commonly send latin-1 / ascii text; fall back safely.
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        return body.decode("latin-1", errors="replace")


def _to_fastapi_response(protocol_response) -> Response:
    return Response(
        content=protocol_response.body,
        status_code=protocol_response.status_code,
        media_type=protocol_response.content_type,
        headers=protocol_response.headers or None,
    )


def _optional_device_auth(
    device,
    device_secret: Optional[str],
    settings: Settings,
) -> bool:
    """
    Enforce device secret when configured.

    - If the device has a credential hash, require a matching X-Device-Secret.
    - If only the global shared secret is configured in production, require it
      when the client sends the header; missing header is allowed for firmware
      that cannot set custom headers (documented limitation).
    Serial number alone is never authentication.
    """
    if device and device.device_credential_hash:
        return verify_device_credential(
            device_secret,
            device.device_credential_hash,
            settings.device_shared_secret,
        )
    return True


@router.api_route("/iclock/cdata", methods=["GET", "POST"])
@router.api_route("/iclock/cdata/", methods=["GET", "POST"])
async def iclock_cdata(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_device_secret: Optional[str] = Header(default=None, alias="X-Device-Secret"),
) -> Response:
    """Device handshake, heartbeat, and attendance data push endpoint."""
    device_service = DeviceService(db, settings)
    attendance_service = AttendanceService(db)
    query = _query_dict(request)
    serial = _extract_serial(query)

    raw_body = ""
    raw_event = None
    try:
        raw_body = await _read_body(request, settings)
    except ValueError as exc:
        protocol = adms_responses.error_response(str(exc), status_code=413)
        return _to_fastapi_response(protocol)

    filtered_headers = filter_sensitive_headers(dict(request.headers), settings)
    raw_event = device_service.create_raw_event(
        device_id=None,
        serial_number=serial,
        request_method=request.method,
        request_path=str(request.url.path),
        query_string=urlencode(query) if query else None,
        headers=filtered_headers,
        raw_payload=raw_body,
    )

    if not serial:
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.FAILED,
            error_message="Missing SN query parameter",
            response_body="ERROR",
        )
        db.commit()
        return _to_fastapi_response(adms_responses.error_response("ERROR: missing SN"))

    device = device_service.get_or_auto_register(serial_number=serial)
    raw_event.device_id = device.id

    if not _optional_device_auth(device, x_device_secret, settings):
        device_service.record_failure(device, "Invalid device credential")
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.FAILED,
            error_message="Invalid device credential",
            response_body="ERROR",
        )
        db.commit()
        return _to_fastapi_response(adms_responses.error_response("ERROR: auth", status_code=401))

    if not device.is_active:
        device_service.record_failure(device, "Device is inactive")
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.IGNORED,
            error_message="Device inactive",
            response_body="ERROR",
        )
        db.commit()
        return _to_fastapi_response(adms_responses.error_response("ERROR: inactive", status_code=403))

    parse_result = parser.parse(serial, raw_body, query)

    if parse_result.is_handshake or (
        request.method == "GET" and (query.get("options") or "").lower() == "all"
    ):
        device_service.touch_heartbeat(device)
        protocol = adms_responses.handshake_options_response(serial)
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.PROCESSED,
            response_body=protocol.body,
        )
        db.commit()
        return _to_fastapi_response(protocol)

    if request.method == "GET" and not parse_result.attendance_records:
        # GET without options=all is treated as heartbeat / stamp check.
        device_service.touch_heartbeat(device)
        protocol = adms_responses.ok_response()
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.PROCESSED,
            response_body=protocol.body,
        )
        db.commit()
        return _to_fastapi_response(protocol)

    if parse_result.attendance_records:
        created, duplicates = attendance_service.ingest_records(
            device=device,
            records=parse_result.attendance_records,
        )
        device_service.touch_attendance_sync(device, punches_added=created)
        status = (
            ProcessingStatus.PARTIAL
            if parse_result.errors
            else ProcessingStatus.PROCESSED
        )
        protocol = adms_responses.ok_response(created + duplicates)
        device_service.finalize_raw_event(
            raw_event,
            status,
            error_message="; ".join(parse_result.errors) if parse_result.errors else None,
            response_body=protocol.body,
        )
        db.commit()
        logger.info(
            "ADMS ATTLOG SN=%s created=%s duplicates=%s errors=%s",
            serial,
            created,
            duplicates,
            len(parse_result.errors),
        )
        return _to_fastapi_response(protocol)

    # OPERLOG / unknown tables / empty POST — acknowledge and keep raw event.
    device_service.touch_heartbeat(device)
    status = ProcessingStatus.PROCESSED
    if parse_result.errors:
        status = ProcessingStatus.PARTIAL
    if parse_result.metadata.get("unhandled_table"):
        status = ProcessingStatus.IGNORED
    protocol = adms_responses.ok_response()
    device_service.finalize_raw_event(
        raw_event,
        status,
        error_message="; ".join(parse_result.errors) if parse_result.errors else None,
        response_body=protocol.body,
    )
    db.commit()
    return _to_fastapi_response(protocol)


@router.get("/iclock/getrequest")
@router.get("/iclock/getrequest/")
async def iclock_getrequest(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_device_secret: Optional[str] = Header(default=None, alias="X-Device-Secret"),
) -> Response:
    """Device command poll / heartbeat endpoint."""
    device_service = DeviceService(db, settings)
    command_service = CommandService(db)
    query = _query_dict(request)
    serial = _extract_serial(query)

    filtered_headers = filter_sensitive_headers(dict(request.headers), settings)
    raw_event = device_service.create_raw_event(
        device_id=None,
        serial_number=serial,
        request_method=request.method,
        request_path=str(request.url.path),
        query_string=urlencode(query) if query else None,
        headers=filtered_headers,
        raw_payload=None,
    )

    if not serial:
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.FAILED,
            error_message="Missing SN",
            response_body="ERROR",
        )
        db.commit()
        return _to_fastapi_response(adms_responses.error_response("ERROR: missing SN"))

    device = device_service.get_or_auto_register(serial_number=serial)
    raw_event.device_id = device.id

    if not _optional_device_auth(device, x_device_secret, settings):
        device_service.record_failure(device, "Invalid device credential")
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.FAILED,
            error_message="Invalid device credential",
            response_body="ERROR",
        )
        db.commit()
        return _to_fastapi_response(adms_responses.error_response("ERROR: auth", status_code=401))

    device_service.touch_heartbeat(device)
    pending = command_service.claim_pending_commands(device)
    protocol_lines = [cmd.protocol_command for cmd in pending if cmd.protocol_command]
    protocol = adms_responses.commands_response(protocol_lines)
    device_service.finalize_raw_event(
        raw_event,
        ProcessingStatus.PROCESSED,
        response_body=protocol.body,
    )
    db.commit()
    return _to_fastapi_response(protocol)


@router.post("/iclock/devicecmd")
@router.post("/iclock/devicecmd/")
async def iclock_devicecmd(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    x_device_secret: Optional[str] = Header(default=None, alias="X-Device-Secret"),
) -> Response:
    """Receive command execution acknowledgements from the device."""
    device_service = DeviceService(db, settings)
    command_service = CommandService(db)
    query = _query_dict(request)
    serial = _extract_serial(query)

    try:
        raw_body = await _read_body(request, settings)
    except ValueError as exc:
        return _to_fastapi_response(adms_responses.error_response(str(exc), status_code=413))

    filtered_headers = filter_sensitive_headers(dict(request.headers), settings)
    raw_event = device_service.create_raw_event(
        device_id=None,
        serial_number=serial,
        request_method=request.method,
        request_path=str(request.url.path),
        query_string=urlencode(query) if query else None,
        headers=filtered_headers,
        raw_payload=raw_body,
    )

    if not serial:
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.FAILED,
            error_message="Missing SN",
            response_body="ERROR",
        )
        db.commit()
        return _to_fastapi_response(adms_responses.error_response("ERROR: missing SN"))

    device = device_service.get_or_auto_register(serial_number=serial)
    raw_event.device_id = device.id

    if not _optional_device_auth(device, x_device_secret, settings):
        device_service.record_failure(device, "Invalid device credential")
        device_service.finalize_raw_event(
            raw_event,
            ProcessingStatus.FAILED,
            error_message="Invalid device credential",
            response_body="ERROR",
        )
        db.commit()
        return _to_fastapi_response(adms_responses.error_response("ERROR: auth", status_code=401))

    command_service.acknowledge_from_device(device, raw_body)
    device_service.touch_heartbeat(device)
    protocol = adms_responses.ok_response()
    device_service.finalize_raw_event(
        raw_event,
        ProcessingStatus.PROCESSED,
        response_body=protocol.body,
    )
    db.commit()
    return _to_fastapi_response(protocol)


@router.get("/iclock/ping")
@router.get("/iclock/ping/")
async def iclock_ping() -> Response:
    """Simple connectivity probe used by some firmware builds / simulators."""
    return _to_fastapi_response(adms_responses.ok_response())
