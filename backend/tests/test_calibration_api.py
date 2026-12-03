"""API tests for calibration processing, history, activation and accuracy tests."""
from __future__ import annotations

import json
import math
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CalibrationRecord, User
from tests.conftest import TARGETS, TRUE_AFFINE, invert_affine

MakeUser = Callable[..., Any]
MakePayload = Callable[..., dict[str, Any]]


async def _active_calibration_json(db: AsyncSession, user_id: int) -> dict[str, Any] | None:
    """users.calibration as the frontend reads it (fresh from the database)."""
    db.expire_all()
    user = await db.get(User, user_id)
    assert user is not None
    return json.loads(user.calibration) if user.calibration else None


async def _process(
    client: httpx.AsyncClient, payload: dict[str, Any]
) -> dict[str, Any]:
    response = await client.post("/calibration/process", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


# --- POST /calibration/process --------------------------------------------------------------


async def test_process_fits_the_tracker_distortion_and_saves_an_active_calibration(
    client: httpx.AsyncClient, db: AsyncSession, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()

    body = await _process(client, calibration_payload(user.id))

    coeffs = body["affine_coefficients"]
    for key, expected in TRUE_AFFINE.items():
        assert coeffs[key] == pytest.approx(expected, abs=0.02 if key[1] != "0" else 5.0), key
    assert len(body["points"]) == len(TARGETS)
    assert all(p["sampleCount"] == 60 for p in body["points"])
    assert body["metrics"]["points_completed"] == len(TARGETS)
    assert body["metrics"]["fit_residual_median_px"] < 5.0

    record = await db.get(CalibrationRecord, body["calibration_id"])
    assert record is not None and record.is_active
    assert record.source == "procedure"
    assert record.settings_json == {"dwell_ms": 1200}
    assert len(record.points_json[0]["samples"]) == 60  # raw samples kept

    active = await _active_calibration_json(db, user.id)
    assert active is not None
    assert active["calibration_id"] == body["calibration_id"]
    assert active["affine_coefficients"] == pytest.approx(coeffs)
    assert body["calibration_data"] == json.dumps(active, indent=2)


async def test_process_ignores_skipped_points(
    client: httpx.AsyncClient, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()

    body = await _process(client, calibration_payload(user.id, skipped=frozenset({0, 8})))

    assert len(body["points"]) == len(TARGETS) - 2
    assert body["metrics"]["points_total"] == len(TARGETS)
    assert body["metrics"]["points_completed"] == len(TARGETS) - 2


async def test_process_with_fewer_than_three_valid_points_is_rejected(
    client: httpx.AsyncClient, db: AsyncSession, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()

    response = await client.post(
        "/calibration/process", json=calibration_payload(user.id, targets=TARGETS[:2])
    )

    assert response.status_code == 422
    assert "3 valid calibration points" in response.json()["detail"]
    records = await db.execute(select(CalibrationRecord.id))
    assert records.first() is None


async def test_process_for_unknown_user_is_404(
    client: httpx.AsyncClient, calibration_payload: MakePayload
) -> None:
    response = await client.post("/calibration/process", json=calibration_payload(999))
    assert response.status_code == 404


async def test_process_rejects_a_malformed_body(client: httpx.AsyncClient) -> None:
    response = await client.post("/calibration/process", json={"user_id": 1})
    assert response.status_code == 422


# --- History, activation, deletion ----------------------------------------------------------


async def test_history_is_most_recent_first_and_only_the_latest_is_active(
    client: httpx.AsyncClient, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()
    older = await _process(client, calibration_payload(user.id, timestamp=1_700_000_000_000))
    newer = await _process(client, calibration_payload(user.id, timestamp=1_700_000_600_000))

    response = await client.get(f"/users/{user.id}/calibrations")

    assert response.status_code == 200
    history = response.json()
    assert [c["id"] for c in history] == [newer["calibration_id"], older["calibration_id"]]
    assert [c["is_active"] for c in history] == [True, False]
    assert "points" not in history[0]  # summaries do not carry raw samples


async def test_history_of_unknown_user_is_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/users/999/calibrations")
    assert response.status_code == 404


async def test_detail_contains_raw_points_and_settings(
    client: httpx.AsyncClient, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()
    created = await _process(client, calibration_payload(user.id))

    response = await client.get(f"/calibrations/{created['calibration_id']}")

    assert response.status_code == 200
    detail = response.json()
    assert detail["settings"] == {"dwell_ms": 1200}
    assert len(detail["points"]) == len(TARGETS)
    assert detail["tests"] == []
    assert (await client.get("/calibrations/999")).status_code == 404


async def test_activate_switches_the_users_active_calibration(
    client: httpx.AsyncClient, db: AsyncSession, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()
    first = await _process(client, calibration_payload(user.id, timestamp=1_700_000_000_000))
    await _process(client, calibration_payload(user.id, timestamp=1_700_000_600_000))

    response = await client.post(f"/calibrations/{first['calibration_id']}/activate")

    assert response.status_code == 200
    assert response.json()["is_active"] is True
    history = (await client.get(f"/users/{user.id}/calibrations")).json()
    assert [c["is_active"] for c in history] == [False, True]
    active = await _active_calibration_json(db, user.id)
    assert active is not None and active["calibration_id"] == first["calibration_id"]


async def test_deleting_the_active_calibration_falls_back_to_the_most_recent_other(
    client: httpx.AsyncClient, db: AsyncSession, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()
    oldest = await _process(client, calibration_payload(user.id, timestamp=1_700_000_000_000))
    middle = await _process(client, calibration_payload(user.id, timestamp=1_700_000_300_000))
    newest = await _process(client, calibration_payload(user.id, timestamp=1_700_000_600_000))

    response = await client.delete(f"/calibrations/{newest['calibration_id']}")

    assert response.status_code == 200
    history = (await client.get(f"/users/{user.id}/calibrations")).json()
    assert [(c["id"], c["is_active"]) for c in history] == [
        (middle["calibration_id"], True),
        (oldest["calibration_id"], False),
    ]
    active = await _active_calibration_json(db, user.id)
    assert active is not None and active["calibration_id"] == middle["calibration_id"]


async def test_deleting_the_last_calibration_clears_the_users_calibration(
    client: httpx.AsyncClient, db: AsyncSession, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()
    only = await _process(client, calibration_payload(user.id))

    assert (await client.delete(f"/calibrations/{only['calibration_id']}")).status_code == 200

    assert await _active_calibration_json(db, user.id) is None
    assert (await client.get(f"/users/{user.id}/calibrations")).json() == []
    assert (await client.delete(f"/calibrations/{only['calibration_id']}")).status_code == 404


async def test_deleting_an_inactive_calibration_keeps_the_active_one(
    client: httpx.AsyncClient, db: AsyncSession, make_user: MakeUser, calibration_payload: MakePayload
) -> None:
    user = await make_user()
    older = await _process(client, calibration_payload(user.id, timestamp=1_700_000_000_000))
    newer = await _process(client, calibration_payload(user.id, timestamp=1_700_000_600_000))

    assert (await client.delete(f"/calibrations/{older['calibration_id']}")).status_code == 200

    active = await _active_calibration_json(db, user.id)
    assert active is not None and active["calibration_id"] == newer["calibration_id"]


# --- Legacy calibrations (users.calibration only, before history existed) -------------------


async def test_legacy_calibration_is_imported_into_the_history(
    client: httpx.AsyncClient, db: AsyncSession, make_user: MakeUser
) -> None:
    legacy = {
        "timestamp": 1_690_000_000_000,
        "affine_coefficients": TRUE_AFFINE,
        "points": [
            {"targetX": 960.0, "targetY": 540.0, "averageGazeX": 880.0, "averageGazeY": 580.0}
        ],
    }
    user = await make_user(calibration=json.dumps(legacy))

    history = (await client.get(f"/users/{user.id}/calibrations")).json()

    assert len(history) == 1
    assert history[0]["source"] == "legacy"
    assert history[0]["is_active"] is True
    assert history[0]["affine_coefficients"] == TRUE_AFFINE
    active = await _active_calibration_json(db, user.id)
    assert active is not None and active["calibration_id"] == history[0]["id"]

    # Imported once only.
    assert len((await client.get(f"/users/{user.id}/calibrations")).json()) == 1


async def test_activating_a_calibration_without_coefficients_is_rejected(
    client: httpx.AsyncClient, make_user: MakeUser
) -> None:
    user = await make_user(calibration=json.dumps({"points": []}))
    history = (await client.get(f"/users/{user.id}/calibrations")).json()

    response = await client.post(f"/calibrations/{history[0]['id']}/activate")

    assert response.status_code == 400


# --- Accuracy tests -------------------------------------------------------------------------


def _test_payload(make_samples: Callable[..., list[dict[str, float]]]) -> dict[str, Any]:
    to_raw = invert_affine(TRUE_AFFINE)
    targets = [(400.0, 300.0), (1500.0, 250.0), (900.0, 800.0)]
    return {
        "points": [
            {
                "position": {"index": i},
                "targetX": t[0],
                "targetY": t[1],
                "samples": make_samples(to_raw(t), n=40, outliers=4),
                "time_to_fixation_ms": 300.0,
            }
            for i, t in enumerate(targets)
        ]
        + [{"position": {"index": 3}, "targetX": 100.0, "targetY": 100.0, "skipped": True}],
        "screen_width": 1920,
        "screen_height": 1080,
    }


async def test_accuracy_test_corrects_raw_samples_with_the_calibration(
    client: httpx.AsyncClient,
    make_user: MakeUser,
    calibration_payload: MakePayload,
    make_samples: Callable[..., list[dict[str, float]]],
) -> None:
    user = await make_user()
    calibration = await _process(client, calibration_payload(user.id))

    response = await client.post(
        f"/calibrations/{calibration['calibration_id']}/tests", json=_test_payload(make_samples)
    )

    assert response.status_code == 200, response.text
    test = response.json()
    assert test["metrics"]["points_total"] == 4
    assert test["metrics"]["points_completed"] == 3
    assert test["metrics"]["accuracy_median_px"] < 5.0
    assert test["metrics"]["accuracy_max_px"] < 10.0
    assert test["points"][3]["result"] is None
    raw = test["points"][0]["samples"][0]
    assert math.isfinite(raw["x"])  # raw samples stored as sent, not corrected

    detail = (await client.get(f"/calibrations/{calibration['calibration_id']}")).json()
    assert detail["tests_count"] == 1
    assert detail["last_test"]["id"] == test["id"]
    assert detail["last_test"]["points"] is None  # summary without samples


async def test_accuracy_test_on_unknown_calibration_is_404(
    client: httpx.AsyncClient, make_samples: Callable[..., list[dict[str, float]]]
) -> None:
    response = await client.post("/calibrations/999/tests", json=_test_payload(make_samples))
    assert response.status_code == 404


async def test_deleting_a_calibration_deletes_its_tests(
    client: httpx.AsyncClient,
    make_user: MakeUser,
    calibration_payload: MakePayload,
    make_samples: Callable[..., list[dict[str, float]]],
) -> None:
    user = await make_user()
    calibration = await _process(client, calibration_payload(user.id))
    cal_id = calibration["calibration_id"]
    test = (await client.post(f"/calibrations/{cal_id}/tests", json=_test_payload(make_samples))).json()

    await client.delete(f"/calibrations/{cal_id}")

    assert (await client.delete(f"/calibration-tests/{test['id']}")).status_code == 404


async def test_delete_accuracy_test(
    client: httpx.AsyncClient,
    make_user: MakeUser,
    calibration_payload: MakePayload,
    make_samples: Callable[..., list[dict[str, float]]],
) -> None:
    user = await make_user()
    cal_id = (await _process(client, calibration_payload(user.id)))["calibration_id"]
    test = (await client.post(f"/calibrations/{cal_id}/tests", json=_test_payload(make_samples))).json()

    assert (await client.delete(f"/calibration-tests/{test['id']}")).status_code == 200

    detail = (await client.get(f"/calibrations/{cal_id}")).json()
    assert detail["tests_count"] == 0
    assert (await client.delete(f"/calibration-tests/{test['id']}")).status_code == 404
