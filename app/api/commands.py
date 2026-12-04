"""Device command queue REST APIs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.device import DeviceCommandCreate, DeviceCommandRead
from app.security.authentication import authenticate_admin
from app.security.authorization import require_admin_role
from app.services.command_service import CommandService
from app.services.device_service import DeviceService

router = APIRouter(tags=["commands"])


@router.post(
    "/api/v1/devices/{device_id}/commands",
    response_model=DeviceCommandRead,
    status_code=status.HTTP_201_CREATED,
)
def enqueue_command(
    device_id: int,
    payload: DeviceCommandCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    device_service = DeviceService(db, settings)
    command_service = CommandService(db)
    device = device_service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    try:
        command = command_service.enqueue(
            device,
            command_type=payload.command_type,
            command_payload=payload.command_payload,
        )
        db.commit()
        db.refresh(command)
        return DeviceCommandRead.model_validate(command)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/api/v1/devices/{device_id}/commands", response_model=list[DeviceCommandRead])
def list_device_commands(
    device_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    device_service = DeviceService(db, settings)
    command_service = CommandService(db)
    device = device_service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    return [DeviceCommandRead.model_validate(item) for item in command_service.list_for_device(device_id)]


@router.get("/api/v1/commands/{command_id}", response_model=DeviceCommandRead)
def get_command(
    command_id: int,
    db: Session = Depends(get_db),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    command_service = CommandService(db)
    command = command_service.get_by_id(command_id)
    if not command:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Command not found")
    return DeviceCommandRead.model_validate(command)


@router.get("/api/v1/devices/{device_id}/supported-commands", response_model=list[str])
def supported_commands(
    device_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth=Depends(authenticate_admin),
):
    require_admin_role(auth)
    device_service = DeviceService(db, settings)
    command_service = CommandService(db)
    device = device_service.get_by_id(device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    return command_service.supported_command_types(device.protocol)
