"""
Simulated ADMS / iClock device client helpers.

This module models commonly observed Push/ADMS HTTP exchanges for automated
tests and local demos. It is NOT a certified ZKTeco firmware emulator and does
not prove K40 / K40 Pro hardware compatibility.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional

import httpx


@dataclass
class SimulatedPunch:
    employee_code: str
    punch_datetime: datetime
    status: str = "0"
    verify: str = "1"
    work_code: str = "0"

    def to_attlog_line(self) -> str:
        stamp = self.punch_datetime.strftime("%Y-%m-%d %H:%M:%S")
        return (
            f"{self.employee_code}\t{stamp}\t{self.status}\t"
            f"{self.verify}\t{self.work_code}\t0\t0"
        )


class ADMSDeviceSimulator:
    """HTTP client that speaks the server's ADMS receiver dialect."""

    def __init__(
        self,
        base_url: str,
        serial_number: str,
        device_secret: Optional[str] = None,
        timeout: float = 30.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.serial_number = serial_number
        self.device_secret = device_secret
        self.client = httpx.Client(base_url=self.base_url, timeout=timeout)

    def _headers(self) -> dict:
        headers = {"Content-Type": "text/plain"}
        if self.device_secret:
            headers["X-Device-Secret"] = self.device_secret
        return headers

    def handshake(self) -> httpx.Response:
        return self.client.get(
            "/iclock/cdata",
            params={"SN": self.serial_number, "options": "all"},
            headers=self._headers(),
        )

    def heartbeat(self) -> httpx.Response:
        return self.client.get(
            "/iclock/getrequest",
            params={"SN": self.serial_number},
            headers=self._headers(),
        )

    def push_attendance(self, punches: Iterable[SimulatedPunch], stamp: str = "9999") -> httpx.Response:
        body = "\n".join(punch.to_attlog_line() for punch in punches) + "\n"
        return self.client.post(
            "/iclock/cdata",
            params={"SN": self.serial_number, "table": "ATTLOG", "Stamp": stamp},
            content=body,
            headers=self._headers(),
        )

    def push_raw(self, table: str, raw_body: str, stamp: str = "1") -> httpx.Response:
        return self.client.post(
            "/iclock/cdata",
            params={"SN": self.serial_number, "table": table, "Stamp": stamp},
            content=raw_body,
            headers=self._headers(),
        )

    def acknowledge_command(self, command_id: int, return_code: int = 0) -> httpx.Response:
        return self.client.post(
            "/iclock/devicecmd",
            params={"SN": self.serial_number},
            content=f"ID={command_id} Return={return_code}\n",
            headers=self._headers(),
        )

    def close(self) -> None:
        self.client.close()
