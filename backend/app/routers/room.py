"""My Room (hardware): patient controls fan, light and door.

The patient drives these from the frontend with eye control
(CV NEXT / PREVIOUS / CONFIRM); the frontend calls this router with
source="eye". A caregiver or manual control can send source="caregiver"
or source="manual".

State is stored per user in the database, so a page reload shows the
real state, and every action is logged in room_commands.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import ROOM_DEFAULT_STATES, RoomCommand, RoomDevice, User
from app.schemas import (
    RoomCommandCreate,
    RoomCommandResponse,
    RoomDeviceResponse,
    RoomStateResponse,
)

router = APIRouter(prefix="/room", tags=["My Room"])

# Which actions are valid for each device.
_VALID_ACTIONS = {
    "fan": {"on", "off", "toggle"},
    "light": {"on", "off", "toggle"},
    "door": {"open", "close", "toggle"},
}


def _seed_devices(db: Session, user: User) -> list[RoomDevice]:
    """Create the 3 room devices for a user on first use, then return them."""
    devices = (
        db.query(RoomDevice)
        .filter(RoomDevice.user_id == user.id)
        .order_by(RoomDevice.device_type)
        .all()
    )
    existing = {d.device_type for d in devices}
    for device_type, state in ROOM_DEFAULT_STATES.items():
        if device_type not in existing:
            devices.append(
                RoomDevice(user_id=user.id, device_type=device_type, state=state)
            )
    if len(devices) > len(existing):
        db.add_all([d for d in devices if d.id is None])
        db.commit()
        devices = (
            db.query(RoomDevice)
            .filter(RoomDevice.user_id == user.id)
            .order_by(RoomDevice.device_type)
            .all()
        )
    return devices


def _apply_action(device_type: str, current_state: str, action: str) -> str:
    if action not in _VALID_ACTIONS[device_type]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Action '{action}' is not valid for {device_type}",
        )
    if action == "toggle":
        if device_type == "door":
            return "closed" if current_state == "open" else "open"
        return "off" if current_state == "on" else "on"
    if device_type == "door":
        return "open" if action == "open" else "closed"
    return "on" if action == "on" else "off"


def _to_device_response(device: RoomDevice) -> RoomDeviceResponse:
    return RoomDeviceResponse(
        device=device.device_type,
        state=device.state,
        updated_at=device.updated_at,
    )


@router.get("/state", response_model=RoomStateResponse)
def get_room_state(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Current state of fan, light and door for the logged-in patient."""
    devices = _seed_devices(db, current_user)
    return RoomStateResponse(devices=[_to_device_response(d) for d in devices])


@router.get("/devices/{device_type}", response_model=RoomDeviceResponse)
def get_device(
    device_type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if device_type not in ROOM_DEFAULT_STATES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unknown device. Use fan, light or door.",
        )
    _seed_devices(db, current_user)
    device = (
        db.query(RoomDevice)
        .filter(
            RoomDevice.user_id == current_user.id,
            RoomDevice.device_type == device_type,
        )
        .first()
    )
    return _to_device_response(device)


@router.post("/command", response_model=RoomCommandResponse)
def send_room_command(
    payload: RoomCommandCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Apply one room action and log it.

    Example: {"device": "fan", "action": "on", "source": "eye"}
    Door: {"device": "door", "action": "open", "source": "eye"}
    """
    devices = _seed_devices(db, current_user)
    device = next(d for d in devices if d.device_type == payload.device)
    new_state = _apply_action(payload.device, device.state, payload.action)

    device.state = new_state
    device.updated_at = datetime.now(timezone.utc)
    command = RoomCommand(
        user_id=current_user.id,
        device_type=payload.device,
        action=payload.action,
        source=payload.source,
        state_after=new_state,
    )
    db.add(command)
    db.commit()
    db.refresh(command)
    return RoomCommandResponse(
        id=command.id,
        device=command.device_type,
        action=command.action,
        source=command.source,
        state_after=command.state_after,
        created_at=command.created_at,
    )


@router.get("/commands", response_model=list[RoomCommandResponse])
def list_room_commands(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Most recent room actions, newest first."""
    rows = (
        db.query(RoomCommand)
        .filter(RoomCommand.user_id == current_user.id)
        .order_by(RoomCommand.created_at.desc(), RoomCommand.id.desc())
        .limit(limit)
        .all()
    )
    return [
        RoomCommandResponse(
            id=r.id,
            device=r.device_type,
            action=r.action,
            source=r.source,
            state_after=r.state_after,
            created_at=r.created_at,
        )
        for r in rows
    ]
