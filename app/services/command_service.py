"""Device command queue service for ADMS getrequest delivery."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.device import Device
from app.models.device_command import CommandStatus, DeviceCommand

# Commands known to be expressible in typical ADMS/Push protocol text.
# Hardware support is firmware-dependent and PENDING verification.
SUPPORTED_ADMS_COMMANDS = {
    "REBOOT": "REBOOT",
    "INFO": "INFO",
    "CLEAR_LOG": "CLEAR LOG",
    "CHECK": "CHECK",
    # Ask device to re-upload attendance buffer (firmware-dependent).
    "DATA_QUERY": (
        "DATA QUERY ATTLOG StartTime=2000-01-01 00:00:00 EndTime=2035-12-31 23:59:59"
    ),
}


class CommandService:
    """Queue and deliver protocol commands to devices."""

    def __init__(self, db: Session):
        self.db = db

    def supported_command_types(self, protocol: str = "adms") -> List[str]:
        if protocol.lower() == "adms":
            return sorted(SUPPORTED_ADMS_COMMANDS.keys())
        return []

    def build_protocol_command(
        self,
        command_id: int,
        command_type: str,
        payload: Optional[Dict] = None,
    ) -> str:
        """
        Build an ADMS-style command line.

        Common community format: C:<id>:<COMMAND>
        Optional payload values may append key=value pairs when provided.
        """
        base = SUPPORTED_ADMS_COMMANDS.get(command_type.upper())
        if not base:
            raise ValueError(
                f"Unsupported command_type={command_type!r}. "
                f"Supported: {', '.join(sorted(SUPPORTED_ADMS_COMMANDS))}"
            )
        extra = ""
        if payload:
            pairs = [f"{key}={value}" for key, value in payload.items()]
            if pairs:
                extra = " " + " ".join(pairs)
        return f"C:{command_id}:{base}{extra}"

    def enqueue(
        self,
        device: Device,
        command_type: str,
        command_payload: Optional[Dict] = None,
    ) -> DeviceCommand:
        if device.protocol.lower() != "adms":
            raise ValueError(f"No command support registered for protocol={device.protocol}")

        if command_type.upper() not in SUPPORTED_ADMS_COMMANDS:
            raise ValueError(
                f"Unsupported command_type={command_type!r}. "
                f"Supported: {', '.join(self.supported_command_types(device.protocol))}"
            )

        command = DeviceCommand(
            device_id=device.id,
            command_type=command_type.upper(),
            command_payload=command_payload,
            status=CommandStatus.PENDING,
        )
        self.db.add(command)
        self.db.flush()
        command.protocol_command = self.build_protocol_command(
            command.id,
            command.command_type,
            command_payload,
        )
        self.db.flush()
        return command

    def list_for_device(self, device_id: int) -> List[DeviceCommand]:
        return list(
            self.db.scalars(
                select(DeviceCommand)
                .where(DeviceCommand.device_id == device_id)
                .order_by(DeviceCommand.created_at.desc())
            ).all()
        )

    def get_by_id(self, command_id: int) -> Optional[DeviceCommand]:
        return self.db.get(DeviceCommand, command_id)

    def claim_pending_commands(self, device: Device, limit: int = 10) -> List[DeviceCommand]:
        """Mark pending commands as DELIVERED and return them for getrequest."""
        pending = list(
            self.db.scalars(
                select(DeviceCommand)
                .where(
                    DeviceCommand.device_id == device.id,
                    DeviceCommand.status == CommandStatus.PENDING,
                )
                .order_by(DeviceCommand.created_at.asc())
                .limit(limit)
            ).all()
        )
        now = datetime.now(timezone.utc)
        for command in pending:
            command.status = CommandStatus.DELIVERED
            command.delivered_at = now
        self.db.flush()
        return pending

    def acknowledge_from_device(self, device: Device, raw_body: str) -> None:
        """
        Parse device command acknowledgements when present.

        Typical observed patterns include lines referencing command IDs.
        Unrecognized bodies are stored against the most recent DELIVERED command.
        """
        now = datetime.now(timezone.utc)
        body = (raw_body or "").strip()

        # Attempt to extract an ID after 'ID=' or 'C:' patterns.
        matched_id: Optional[int] = None
        for token in body.replace("\n", " ").split():
            upper = token.upper()
            if upper.startswith("ID="):
                try:
                    matched_id = int(token.split("=", 1)[1])
                except ValueError:
                    continue
            elif upper.startswith("C:") and upper.count(":") >= 1:
                parts = token.split(":")
                if len(parts) >= 2 and parts[1].isdigit():
                    matched_id = int(parts[1])

        if matched_id is not None:
            command = self.get_by_id(matched_id)
            if command and command.device_id == device.id:
                command.status = CommandStatus.ACKNOWLEDGED
                command.acknowledged_at = now
                command.response_payload = body
                self.db.flush()
                return

        latest = self.db.scalar(
            select(DeviceCommand)
            .where(
                DeviceCommand.device_id == device.id,
                DeviceCommand.status == CommandStatus.DELIVERED,
            )
            .order_by(DeviceCommand.delivered_at.desc())
            .limit(1)
        )
        if latest:
            latest.status = CommandStatus.ACKNOWLEDGED
            latest.acknowledged_at = now
            latest.response_payload = body
            self.db.flush()
