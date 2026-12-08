"""Smart Monitor: vital signs (temperature + heart rate).

A sensor / ESP32 / manual entry posts readings here; the frontend and
the caregiver dashboard read the latest reading and the history.

Readings are flagged only as "normal" / "low" / "high" against the
reference ranges in app.schemas (36.0-37.5 C, 60-100 bpm). That flag
is not a diagnosis. Clinical interpretation belongs to a doctor.
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User, VitalReading
from app.schemas import (
    VitalReadingCreate,
    VitalReadingResponse,
    VitalSummaryResponse,
    flag_heart_rate,
    flag_temperature,
)

router = APIRouter(prefix="/monitor", tags=["Smart Monitor"])


def _to_response(reading: VitalReading) -> VitalReadingResponse:
    return VitalReadingResponse(
        id=reading.id,
        temperature_c=reading.temperature_c,
        heart_rate_bpm=reading.heart_rate_bpm,
        temperature_flag=flag_temperature(reading.temperature_c),
        heart_rate_flag=flag_heart_rate(reading.heart_rate_bpm),
        source=reading.source,
        recorded_at=reading.recorded_at,
        created_at=reading.created_at,
    )


@router.post(
    "/vitals",
    response_model=VitalReadingResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_vital_reading(
    payload: VitalReadingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Store one reading. Example: {"temperature_c": 36.8, "heart_rate_bpm": 72}"""
    reading = VitalReading(
        user_id=current_user.id,
        temperature_c=payload.temperature_c,
        heart_rate_bpm=payload.heart_rate_bpm,
        source=payload.source,
        recorded_at=payload.recorded_at or datetime.now(timezone.utc),
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)
    return _to_response(reading)


@router.get("/vitals/latest", response_model=VitalReadingResponse)
def get_latest_vitals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reading = (
        db.query(VitalReading)
        .filter(VitalReading.user_id == current_user.id)
        .order_by(VitalReading.recorded_at.desc(), VitalReading.id.desc())
        .first()
    )
    if reading is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No vital readings yet for this user",
        )
    return _to_response(reading)


@router.get("/vitals/history", response_model=list[VitalReadingResponse])
def get_vitals_history(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Most recent readings, newest first."""
    rows = (
        db.query(VitalReading)
        .filter(VitalReading.user_id == current_user.id)
        .order_by(VitalReading.recorded_at.desc(), VitalReading.id.desc())
        .limit(limit)
        .all()
    )
    return [_to_response(r) for r in rows]


@router.get("/vitals/summary", response_model=VitalSummaryResponse)
def get_vitals_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Latest reading + totals, with a count of out-of-range readings
    in the last 24 hours."""
    latest = (
        db.query(VitalReading)
        .filter(VitalReading.user_id == current_user.id)
        .order_by(VitalReading.recorded_at.desc(), VitalReading.id.desc())
        .first()
    )
    total = (
        db.query(VitalReading)
        .filter(VitalReading.user_id == current_user.id)
        .count()
    )
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    recent = (
        db.query(VitalReading)
        .filter(
            VitalReading.user_id == current_user.id,
            VitalReading.recorded_at >= since,
        )
        .all()
    )
    abnormal = sum(
        1
        for r in recent
        if flag_temperature(r.temperature_c) in ("low", "high")
        or flag_heart_rate(r.heart_rate_bpm) in ("low", "high")
    )
    return VitalSummaryResponse(
        latest=_to_response(latest) if latest else None,
        total_readings=total,
        abnormal_last_24h=abnormal,
    )
