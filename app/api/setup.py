"""Connection details for configuring biometric machines and HRMS pull APIs."""

from __future__ import annotations

from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Request

from app.config import Settings, get_settings
from app.security.authentication import authenticate_admin
from app.security.authorization import require_admin_role

router = APIRouter(prefix="/api/v1/setup", tags=["setup"])


def _public_base(request: Request, settings: Settings) -> str:
    configured = (settings.public_server_url or "").strip().rstrip("/")
    if configured:
        return configured
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    return f"{proto}://{host}".rstrip("/")


@router.get("/connection-info")
def connection_info(
    request: Request,
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    """
    Values to enter on the biometric device for ADMS / Push communication.

    Menu labels differ by firmware. Physical K40/K40 Pro compatibility is pending verification.
    """
    require_admin_role(auth)

    base = _public_base(request, settings)
    parsed = urlparse(base)
    host_only = parsed.hostname or ""
    port = parsed.port
    if port is None:
        port = 443 if parsed.scheme == "https" else 80

    serial_example = "YOUR_DEVICE_SERIAL"
    return {
        "server_url": base,
        "server_host": host_only,
        "server_port": port,
        "protocol": "ADMS / Push (iClock)",
        "use_https": parsed.scheme == "https",
        "adms_paths": {
            "handshake": f"{base}/iclock/cdata?SN={serial_example}&options=all",
            "attendance_push": f"{base}/iclock/cdata?SN={serial_example}&table=ATTLOG",
            "command_poll": f"{base}/iclock/getrequest?SN={serial_example}",
            "command_ack": f"{base}/iclock/devicecmd?SN={serial_example}",
        },
        "machine_fields": [
            {"label": "Cloud / ADMS / Push", "value": "Enable / ON"},
            {"label": "Server Address / Domain Name", "value": host_only or base},
            {"label": "Server URL (if full URL required)", "value": base},
            {"label": "Server Port", "value": str(port)},
            {"label": "HTTPS / SSL", "value": "ON" if parsed.scheme == "https" else "OFF"},
            {"label": "Serial Number", "value": "Read from device sticker / Comm settings — register it in Admin → Devices first"},
        ],
        "steps": [
            "Register the device serial number in Admin → Devices (or it will auto-register on first contact).",
            "On the biometric machine, open Comm / Network / Cloud / ADMS / Push settings (label varies by firmware).",
            "Enable cloud / ADMS / Push mode.",
            f"Enter server host: {host_only or base}",
            f"Enter server port: {port}",
            f"Set HTTPS/SSL to {'ON' if parsed.scheme == 'https' else 'OFF'} to match this server.",
            "Save settings and reboot the device if required by the firmware.",
            "Confirm handshake in Admin → Devices (Last seen) and watch Admin → Punches → Live.",
        ],
        "notes": [
            "Exact menu names differ by ZKTeco firmware — verify against your device manual.",
            "Do not use the device public/NAT IP for identity; the server identifies devices by serial number.",
            "Hardware compatibility with physical K40 / K40 Pro remains PENDING verification.",
            "Set PUBLIC_SERVER_URL in .env if devices must use a DNS name different from this admin page URL.",
        ],
    }


@router.get("/hrms-api")
def hrms_api_info(
    request: Request,
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    """
    Copy-ready details for another system to pull punches with X-API-Key.
    """
    require_admin_role(auth)
    base = _public_base(request, settings)
    punches_url = f"{base}/api/v1/integrations/punches"
    live_url = f"{base}/api/v1/integrations/punches/live"
    devices_url = f"{base}/api/v1/integrations/devices"
    header_name = "X-API-Key"
    placeholder = "YOUR_API_KEY"

    curl_all = (
        f'curl -sS -H "{header_name}: {placeholder}" '
        f'"{punches_url}?page=1&page_size=100"'
    )
    curl_filtered = (
        f'curl -sS -H "{header_name}: {placeholder}" '
        f'"{punches_url}?employee_code=EMP1001&start_date=2026-12-01T00:00:00&end_date=2026-12-31T23:59:59"'
    )
    curl_live = (
        f'curl -sS -H "{header_name}: {placeholder}" '
        f'"{live_url}?live_minutes=60&page_size=30"'
    )

    return {
        "auth": {
            "header_name": header_name,
            "header_value": placeholder,
            "example_header": f"{header_name}: {placeholder}",
            "notes": [
                "Create keys in Admin → API (set an expiry if needed).",
                "Send X-API-Key on every HRMS request — never in the URL.",
                "Env API_KEY still works as a bootstrap fallback.",
            ],
        },
        "endpoints": {
            "pull_all_punches": {
                "method": "GET",
                "url": punches_url,
                "query_params": [
                    "page",
                    "page_size",
                    "start_date",
                    "end_date",
                    "employee_code",
                    "device_id",
                    "device_serial",
                    "location_name",
                ],
            },
            "pull_live_punches": {
                "method": "GET",
                "url": live_url,
                "query_params": ["live_minutes", "page_size", "device_serial"],
            },
            "add_device": {
                "method": "POST",
                "url": devices_url,
                "body_example": {
                    "serial_number": "DEVICE001",
                    "device_name": "ATM Reader",
                    "location_name": "ATM-01",
                    "model": "K40",
                    "protocol": "adms",
                },
            },
        },
        "examples": {
            "curl_all_punches": curl_all,
            "curl_filtered_punches": curl_filtered,
            "curl_live_punches": curl_live,
            "javascript_fetch": (
                "const res = await fetch('"
                + punches_url
                + "?page_size=100', {\n"
                + "  headers: { '"
                + header_name
                + "': '"
                + placeholder
                + "' }\n"
                + "});\n"
                + "const data = await res.json();"
            ),
        },

        "sample_response": {
            "items": [
                {
                    "id": 1,
                    "employee_code": "EMP1001",
                    "punch_datetime": "2026-12-04T09:30:00",
                    "punch_type": "CHECK_IN",
                    "verification_type": "FINGERPRINT",
                    "device_serial": "DEVICE001",
                    "location_name": "ATM-01",
                    "normalized_json": {
                        "device_serial": "DEVICE001",
                        "employee_code": "EMP1001",
                        "punch_datetime": "2026-12-04T09:30:00",
                        "punch_type": "CHECK_IN",
                        "verification_type": "FINGERPRINT",
                        "source": "BIOMETRIC_DEVICE",
                    },
                }
            ],
            "total": 1,
            "page": 1,
            "page_size": 100,
        },
    }
