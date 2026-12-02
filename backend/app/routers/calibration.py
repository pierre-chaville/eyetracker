from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas import MessageResponse
from app.services.calibration import (
    CalibrationDetail,
    CalibrationRequest,
    CalibrationResponse,
    CalibrationSummary,
    CalibrationTestRead,
    CalibrationTestRequest,
    activate_calibration,
    create_calibration_test,
    delete_calibration,
    delete_calibration_test,
    get_calibration,
    list_calibrations,
    process_calibration_data,
)

router = APIRouter(tags=["calibration"])


@router.post("/calibration/start", response_model=MessageResponse)
async def start_calibration() -> MessageResponse:
    """Start calibration process."""
    return MessageResponse(success=True, message="Calibration started")


@router.post("/calibration/process", response_model=CalibrationResponse)
async def process_calibration(
    request: CalibrationRequest,
    session: AsyncSession = Depends(get_session),
) -> CalibrationResponse:
    """Process a calibration run, store it in the user's history and make it active."""
    return await process_calibration_data(request, session)


@router.get("/users/{user_id}/calibrations", response_model=List[CalibrationSummary])
async def get_user_calibrations(
    user_id: int,
    session: AsyncSession = Depends(get_session),
) -> List[CalibrationSummary]:
    """Calibration history of a user (most recent first, without raw samples)."""
    return await list_calibrations(session, user_id)


@router.get("/calibrations/{calibration_id}", response_model=CalibrationDetail)
async def get_calibration_detail(
    calibration_id: int,
    session: AsyncSession = Depends(get_session),
) -> CalibrationDetail:
    """Full calibration with raw samples, per-point results and tests."""
    return await get_calibration(session, calibration_id)


@router.post("/calibrations/{calibration_id}/activate", response_model=CalibrationDetail)
async def activate(
    calibration_id: int,
    session: AsyncSession = Depends(get_session),
) -> CalibrationDetail:
    """Use this calibration for the user."""
    return await activate_calibration(session, calibration_id)


@router.delete("/calibrations/{calibration_id}", response_model=MessageResponse)
async def remove_calibration(
    calibration_id: int,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    await delete_calibration(session, calibration_id)
    return MessageResponse(success=True, message="Calibration deleted")


@router.post("/calibrations/{calibration_id}/tests", response_model=CalibrationTestRead)
async def add_test(
    calibration_id: int,
    request: CalibrationTestRequest,
    session: AsyncSession = Depends(get_session),
) -> CalibrationTestRead:
    """Store an accuracy test of this calibration (raw samples are corrected server-side)."""
    return await create_calibration_test(session, calibration_id, request)


@router.delete("/calibration-tests/{test_id}", response_model=MessageResponse)
async def remove_test(
    test_id: int,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    await delete_calibration_test(session, test_id)
    return MessageResponse(success=True, message="Test deleted")
