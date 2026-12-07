"""Background watch: keep device status consistent; queue light sync commands."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import Settings
from app.database.session import SessionLocal
from app.models.device import Device
from app.models.device_command import CommandStatus, DeviceCommand
from app.services.command_service import CommandService
from app.services.device_service import DeviceService

logger = logging.getLogger(__name__)

WATCH_INTERVAL_SECONDS = 5
# Do not spam the command queue; at most one CHECK per device in this window.
CHECK_COOLDOWN_SECONDS = 60


async def device_watch_loop(settings: Settings, stop: asyncio.Event) -> None:
    """
    Every 5s:
    - Re-assert ONLINE for active devices that have contacted us (no false OFFLINE).
    - If a device has been quiet longer than cooldown, queue CHECK so the next
      getrequest asks it to stay in sync (device must still dial out — ADMS).
    """
    logger.info("Device watch started (interval=%ss)", WATCH_INTERVAL_SECONDS)
    while not stop.is_set():
        try:
            await asyncio.to_thread(_watch_once, settings)
        except Exception:  # noqa: BLE001 - never kill the app loop
            logger.exception("Device watch tick failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=WATCH_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass
    logger.info("Device watch stopped")


def _watch_once(settings: Settings) -> None:
    db = SessionLocal()
    try:
        device_service = DeviceService(db, settings)
        command_service = CommandService(db)
        devices = list(
            db.scalars(select(Device).where(Device.is_active.is_(True))).all()
        )
        now = datetime.now(timezone.utc)
        for device in devices:
            device_service.refresh_online_status(device, persist=True)
            if not device.last_seen_at:
                continue
            last = device.last_seen_at
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            # Only nudge devices that have gone quiet (missed heartbeats).
            if now - last < timedelta(seconds=CHECK_COOLDOWN_SECONDS):
                continue
            if _has_recent_or_pending_check(db, device.id, now):
                continue
            try:
                command_service.enqueue(device, "CHECK")
            except ValueError:
                continue
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _has_recent_or_pending_check(db, device_id: int, now: datetime) -> bool:
    pending = db.scalar(
        select(DeviceCommand.id)
        .where(
            DeviceCommand.device_id == device_id,
            DeviceCommand.command_type == "CHECK",
            DeviceCommand.status == CommandStatus.PENDING,
        )
        .limit(1)
    )
    if pending is not None:
        return True
    since = now - timedelta(seconds=CHECK_COOLDOWN_SECONDS)
    recent = db.scalar(
        select(DeviceCommand.id)
        .where(
            DeviceCommand.device_id == device_id,
            DeviceCommand.command_type == "CHECK",
            DeviceCommand.created_at >= since,
        )
        .limit(1)
    )
    return recent is not None
