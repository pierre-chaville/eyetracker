"""
Calibration module: processing, history and accuracy tests.

- Every calibration run is stored in ``calibrations`` with its raw samples, per-point timings,
  the settings used, the affine coefficients and quality metrics.
- The active calibration is mirrored into ``users.calibration`` (JSON read by the frontend).
- Tests (random targets, gaze corrected with a calibration) are stored in ``calibration_tests``.

See ``calibration_metrics`` for metric definitions.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CalibrationRecord, CalibrationTest, User
from app.services.calibration_metrics import (
    calibration_metrics,
    fit_affine,
    geometric_median,
    process_test_point,
    spread_diameter,
    test_metrics,
    valid_xy,
)
from app.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class CalibrationPointData(BaseModel):
    """Data for a single calibration / test target."""

    position: dict
    targetX: float
    targetY: float
    samples: List[dict] = Field(default_factory=list)
    skipped: bool = False
    time_to_fixation_ms: Optional[float] = None
    time_to_complete_ms: Optional[float] = None
    attempts: Optional[int] = None


class CalibrationRequest(BaseModel):
    """Request to process calibration data."""

    user_id: int
    points: List[CalibrationPointData]
    timestamp: Optional[int] = None
    screen_width: Optional[float] = None
    screen_height: Optional[float] = None
    settings: Optional[Dict[str, Any]] = None


class CalibrationPointResult(BaseModel):
    """Result for a processed calibration point."""

    position: dict
    targetX: float
    targetY: float
    averageGazeX: float
    averageGazeY: float
    averageScreenX: float
    averageScreenY: float
    sampleCount: int
    offsetX: float
    offsetY: float
    gaze_spread_diameter: float


class AffineCoefficients(BaseModel):
    a0: float
    a1: float
    a2: float
    b0: float
    b1: float
    b2: float


class CalibrationResponse(BaseModel):
    """Response with processed calibration data."""

    user_id: int
    timestamp: int
    points: List[CalibrationPointResult]
    affine_coefficients: Optional[AffineCoefficients] = None
    calibration_data: str
    calibration_id: Optional[int] = None
    metrics: Optional[Dict[str, Any]] = None


class CalibrationTestRequest(BaseModel):
    points: List[CalibrationPointData]
    screen_width: Optional[float] = None
    screen_height: Optional[float] = None
    settings: Optional[Dict[str, Any]] = None


class CalibrationTestRead(BaseModel):
    id: int
    calibration_id: int
    user_id: int
    created_at: Optional[datetime] = None
    screen_width: Optional[float] = None
    screen_height: Optional[float] = None
    metrics: Optional[Dict[str, Any]] = None
    settings: Optional[Dict[str, Any]] = None
    points: Optional[List[Dict[str, Any]]] = None


class CalibrationSummary(BaseModel):
    id: int
    user_id: int
    created_at: Optional[datetime] = None
    is_active: bool
    source: str
    screen_width: Optional[float] = None
    screen_height: Optional[float] = None
    metrics: Optional[Dict[str, Any]] = None
    affine_coefficients: Optional[Dict[str, Any]] = None
    tests_count: int = 0
    last_test: Optional[CalibrationTestRead] = None


class CalibrationDetail(CalibrationSummary):
    settings: Optional[Dict[str, Any]] = None
    points: Optional[List[Dict[str, Any]]] = None
    tests: List[CalibrationTestRead] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    """DB stores naive UTC; mark it as UTC so clients convert to local time correctly."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _test_read(test: CalibrationTest, with_points: bool) -> CalibrationTestRead:
    return CalibrationTestRead(
        id=test.id,
        calibration_id=test.calibration_id,
        user_id=test.user_id,
        created_at=_utc(test.created_at),
        screen_width=test.screen_width,
        screen_height=test.screen_height,
        metrics=test.metrics_json,
        settings=test.settings_json if with_points else None,
        points=test.points_json if with_points else None,
    )


async def _get_user(session: AsyncSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with id {user_id} not found")
    return user


async def _get_record(session: AsyncSession, calibration_id: int) -> CalibrationRecord:
    record = await session.get(CalibrationRecord, calibration_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Calibration with id {calibration_id} not found"
        )
    return record


async def _tests_of(session: AsyncSession, calibration_id: int) -> List[CalibrationTest]:
    result = await session.execute(
        select(CalibrationTest)
        .where(CalibrationTest.calibration_id == calibration_id)
        .order_by(CalibrationTest.created_at.desc(), CalibrationTest.id.desc())
    )
    return list(result.scalars().all())


def _active_json(record: CalibrationRecord) -> str:
    """JSON stored in users.calibration (format read by frontend parseCalibrationData)."""
    created = _utc(record.created_at) or datetime.now(timezone.utc)
    data: Dict[str, Any] = {
        "calibration_id": record.id,
        "timestamp": int(created.timestamp() * 1000),
        "points": [p["result"] for p in (record.points_json or []) if p.get("result")],
        "metrics": record.metrics_json,
        "version": "2.0",
    }
    if record.affine_coefficients:
        data["affine_coefficients"] = record.affine_coefficients
    return json.dumps(data, indent=2)


async def _activate(session: AsyncSession, user: User, record: Optional[CalibrationRecord]) -> None:
    """Make ``record`` the user's active calibration (None = no calibration). Caller commits."""
    result = await session.execute(
        select(CalibrationRecord).where(CalibrationRecord.user_id == user.id, CalibrationRecord.is_active.is_(True))
    )
    for other in result.scalars().all():
        other.is_active = False
        session.add(other)
    if record is not None:
        record.is_active = True
        session.add(record)
        user.calibration = _active_json(record)
    else:
        user.calibration = None
    user.updated_at = datetime.utcnow()
    session.add(user)


async def _ensure_legacy_imported(session: AsyncSession, user: User) -> None:
    """Import a calibration saved before history existed (users.calibration only) as a record."""
    if not user.calibration:
        return
    try:
        data = json.loads(user.calibration)
    except (TypeError, ValueError):
        return
    if not isinstance(data, dict) or data.get("calibration_id"):
        return
    existing = await session.execute(
        select(CalibrationRecord.id).where(CalibrationRecord.user_id == user.id).limit(1)
    )
    if existing.first() is not None:
        return

    points = [
        {
            "position": p.get("position"),
            "targetX": p.get("targetX"),
            "targetY": p.get("targetY"),
            "skipped": False,
            "samples": [],
            "result": p,
        }
        for p in data.get("points", [])
        if isinstance(p, dict) and "averageGazeX" in p
    ]
    coeffs = data.get("affine_coefficients")
    created = None
    if isinstance(data.get("timestamp"), (int, float)):
        created = datetime.utcfromtimestamp(data["timestamp"] / 1000)
    record = CalibrationRecord(
        user_id=user.id,
        created_at=created or datetime.utcnow(),
        source="legacy",
        points_json=points,
        affine_coefficients=coeffs,
        metrics_json=calibration_metrics(points, coeffs, None),
    )
    session.add(record)
    await session.flush()
    await _activate(session, user, record)
    await session.commit()
    logger.info("Imported legacy calibration of user %s as calibration %s", user.id, record.id)


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------


async def process_calibration_data(request: CalibrationRequest, session: AsyncSession) -> CalibrationResponse:
    """Process a calibration run, store it with raw data and metrics, and make it active."""
    user = await _get_user(session, request.user_id)

    stored_points: List[Dict[str, Any]] = []
    processed_points: List[CalibrationPointResult] = []
    for point_data in request.points:
        stored: Dict[str, Any] = point_data.model_dump()
        stored["result"] = None
        valid = valid_xy(point_data.samples)
        if not point_data.skipped and valid:
            center = geometric_median(valid)
            screen = [s for s in point_data.samples if s.get("screenX") is not None and s.get("screenY") is not None]
            result = CalibrationPointResult(
                position=point_data.position,
                targetX=point_data.targetX,
                targetY=point_data.targetY,
                averageGazeX=center[0],
                averageGazeY=center[1],
                averageScreenX=sum(s["screenX"] for s in screen) / len(screen) if screen else 0.0,
                averageScreenY=sum(s["screenY"] for s in screen) / len(screen) if screen else 0.0,
                sampleCount=len(valid),
                offsetX=point_data.targetX - center[0],
                offsetY=point_data.targetY - center[1],
                gaze_spread_diameter=spread_diameter(valid, center),
            )
            processed_points.append(result)
            stored["result"] = result.model_dump()
        stored_points.append(stored)

    coeffs = fit_affine(
        [(p.averageGazeX, p.averageGazeY) for p in processed_points],
        [(p.targetX, p.targetY) for p in processed_points],
        [p.sampleCount for p in processed_points],
    )
    if coeffs is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least 3 valid calibration points are required",
        )
    metrics = calibration_metrics(stored_points, coeffs, request.screen_height)

    created = (
        datetime.utcfromtimestamp(request.timestamp / 1000) if request.timestamp else datetime.utcnow()
    )
    record = CalibrationRecord(
        user_id=user.id,
        created_at=created,
        source="procedure",
        screen_width=request.screen_width,
        screen_height=request.screen_height,
        settings_json=request.settings,
        points_json=stored_points,
        affine_coefficients=coeffs,
        metrics_json=metrics,
    )
    session.add(record)
    await session.flush()
    await _activate(session, user, record)
    await session.commit()
    await session.refresh(record)

    logger.info("Calibration %s saved for user %s: %s", record.id, user.id, metrics)
    return CalibrationResponse(
        user_id=user.id,
        timestamp=int(_utc(record.created_at).timestamp() * 1000),
        points=processed_points,
        affine_coefficients=AffineCoefficients(**coeffs),
        calibration_data=user.calibration or "",
        calibration_id=record.id,
        metrics=metrics,
    )


async def list_calibrations(session: AsyncSession, user_id: int) -> List[CalibrationSummary]:
    user = await _get_user(session, user_id)
    await _ensure_legacy_imported(session, user)
    result = await session.execute(
        select(CalibrationRecord)
        .where(CalibrationRecord.user_id == user_id)
        .order_by(CalibrationRecord.created_at.desc(), CalibrationRecord.id.desc())
    )
    summaries = []
    for record in result.scalars().all():
        tests = await _tests_of(session, record.id)
        summaries.append(
            CalibrationSummary(
                id=record.id,
                user_id=record.user_id,
                created_at=_utc(record.created_at),
                is_active=record.is_active,
                source=record.source,
                screen_width=record.screen_width,
                screen_height=record.screen_height,
                metrics=record.metrics_json,
                affine_coefficients=record.affine_coefficients,
                tests_count=len(tests),
                last_test=_test_read(tests[0], with_points=False) if tests else None,
            )
        )
    return summaries


async def get_calibration(session: AsyncSession, calibration_id: int) -> CalibrationDetail:
    record = await _get_record(session, calibration_id)
    tests = await _tests_of(session, record.id)
    return CalibrationDetail(
        id=record.id,
        user_id=record.user_id,
        created_at=_utc(record.created_at),
        is_active=record.is_active,
        source=record.source,
        screen_width=record.screen_width,
        screen_height=record.screen_height,
        metrics=record.metrics_json,
        affine_coefficients=record.affine_coefficients,
        tests_count=len(tests),
        last_test=_test_read(tests[0], with_points=False) if tests else None,
        settings=record.settings_json,
        points=record.points_json,
        tests=[_test_read(t, with_points=True) for t in tests],
    )


async def activate_calibration(session: AsyncSession, calibration_id: int) -> CalibrationDetail:
    record = await _get_record(session, calibration_id)
    if not record.affine_coefficients:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Calibration has no coefficients")
    user = await _get_user(session, record.user_id)
    await _activate(session, user, record)
    await session.commit()
    return await get_calibration(session, calibration_id)


async def delete_calibration(session: AsyncSession, calibration_id: int) -> None:
    """Delete a calibration and its tests. If it was active, the most recent remaining one becomes active."""
    record = await _get_record(session, calibration_id)
    user = await _get_user(session, record.user_id)
    was_active = record.is_active
    await session.execute(delete(CalibrationTest).where(CalibrationTest.calibration_id == calibration_id))
    await session.delete(record)
    await session.flush()
    if was_active:
        result = await session.execute(
            select(CalibrationRecord)
            .where(CalibrationRecord.user_id == user.id, CalibrationRecord.affine_coefficients.is_not(None))
            .order_by(CalibrationRecord.created_at.desc(), CalibrationRecord.id.desc())
            .limit(1)
        )
        await _activate(session, user, result.scalars().first())
    await session.commit()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


async def create_calibration_test(
    session: AsyncSession, calibration_id: int, request: CalibrationTestRequest
) -> CalibrationTestRead:
    """Correct the raw test samples with the calibration, compute accuracy/stability/timing and store."""
    record = await _get_record(session, calibration_id)
    coeffs = record.affine_coefficients

    stored_points = []
    for point in request.points:
        stored = point.model_dump()
        stored["result"] = process_test_point(stored, coeffs)
        stored_points.append(stored)
    metrics = test_metrics(stored_points, request.screen_height)

    test = CalibrationTest(
        calibration_id=record.id,
        user_id=record.user_id,
        screen_width=request.screen_width,
        screen_height=request.screen_height,
        settings_json=request.settings,
        points_json=stored_points,
        metrics_json=metrics,
    )
    session.add(test)
    await session.commit()
    await session.refresh(test)
    logger.info("Calibration test %s (calibration %s): %s", test.id, record.id, metrics)
    return _test_read(test, with_points=True)


async def delete_calibration_test(session: AsyncSession, test_id: int) -> None:
    test = await session.get(CalibrationTest, test_id)
    if not test:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Test with id {test_id} not found")
    await session.delete(test)
    await session.commit()


__all__ = [
    "CalibrationRequest",
    "CalibrationResponse",
    "CalibrationTestRequest",
    "CalibrationTestRead",
    "CalibrationSummary",
    "CalibrationDetail",
    "process_calibration_data",
    "list_calibrations",
    "get_calibration",
    "activate_calibration",
    "delete_calibration",
    "create_calibration_test",
    "delete_calibration_test",
]
