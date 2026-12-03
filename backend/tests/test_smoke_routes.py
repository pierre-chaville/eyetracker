"""Smoke tests for routes with fixed answers."""
from __future__ import annotations

import httpx


async def test_root_and_health(client: httpx.AsyncClient) -> None:
    assert (await client.get("/")).json() == {"message": "Eye Tracker API", "status": "running"}
    assert (await client.get("/health")).json() == {"status": "healthy"}


async def test_eye_tracking_endpoints_are_stubs(client: httpx.AsyncClient) -> None:
    """Gaze data goes from the Tobii bridge straight to the frontend; these only acknowledge."""
    start = await client.post("/eye-tracking/start")
    stop = await client.post("/eye-tracking/stop")
    status = await client.get("/eye-tracking/status")

    assert start.json() == {"success": True, "message": "Eye tracking started"}
    assert stop.json() == {"success": True, "message": "Eye tracking stopped"}
    assert status.json() == {"is_active": False, "calibration_status": "not_calibrated"}


async def test_calibration_start_acknowledges(client: httpx.AsyncClient) -> None:
    response = await client.post("/calibration/start")
    assert response.json() == {"success": True, "message": "Calibration started"}
