"""Tests for the pure calibration computations (no database)."""
from __future__ import annotations

import math
from collections.abc import Callable

import pytest

# Imported as a module: the function `test_metrics` would otherwise be collected by pytest.
from app.services import calibration_metrics as cm
from tests.conftest import TARGETS, TRUE_AFFINE, invert_affine

to_raw = invert_affine(TRUE_AFFINE)


def _assert_coeffs_close(actual: dict[str, float] | None, expected: dict[str, float], tol: float):
    assert actual is not None
    for key, value in expected.items():
        assert actual[key] == pytest.approx(value, abs=tol), key


# --- valid_xy -------------------------------------------------------------------------------


def test_valid_xy_keeps_only_finite_numeric_points() -> None:
    samples = [
        {"x": 1, "y": 2},
        {"x": "3.5", "y": "4"},  # numeric strings are accepted
        {"x": None, "y": 1},
        {"x": 1},
        {"x": float("nan"), "y": 1},
        {"x": 1, "y": float("inf")},
        {"x": "abc", "y": 1},
        {"x": [1], "y": 1},
    ]
    assert cm.valid_xy(samples) == [(1.0, 2.0), (3.5, 4.0)]


def test_valid_xy_handles_none_and_empty() -> None:
    assert cm.valid_xy(None) == []  # type: ignore[arg-type]
    assert cm.valid_xy([]) == []


# --- geometric_median / spread_diameter -----------------------------------------------------


def test_geometric_median_of_empty_is_origin() -> None:
    assert cm.geometric_median([]) == (0.0, 0.0)


def test_geometric_median_with_few_points_uses_coordinate_wise_median() -> None:
    assert cm.geometric_median([(0.0, 0.0), (10.0, 4.0)]) == (5.0, 2.0)


def test_geometric_median_of_symmetric_cloud_is_its_center() -> None:
    points = [(100.0 + dx, 200.0 + dy) for dx, dy in [(-5, 0), (5, 0), (0, -5), (0, 5)]]
    x, y = cm.geometric_median(points)
    assert (x, y) == (pytest.approx(100.0, abs=1e-3), pytest.approx(200.0, abs=1e-3))


def test_geometric_median_resists_outliers_where_mean_does_not(
    make_samples: Callable[..., list[dict[str, float]]],
) -> None:
    center = (500.0, 400.0)
    points = cm.valid_xy(make_samples(center, n=100, noise=3.0, outliers=20))

    gx, gy = cm.geometric_median(points)
    mean_x = sum(p[0] for p in points) / len(points)
    mean_y = sum(p[1] for p in points) / len(points)

    median_error = math.hypot(gx - center[0], gy - center[1])
    mean_error = math.hypot(mean_x - center[0], mean_y - center[1])
    assert median_error < 5.0
    assert mean_error > 50.0


def test_spread_diameter_is_twice_the_median_distance() -> None:
    center = (0.0, 0.0)
    ring = [(10.0 * math.cos(a), 10.0 * math.sin(a)) for a in (0.0, 1.0, 2.0, 3.0, 4.0)]
    assert cm.spread_diameter(ring, center) == pytest.approx(20.0)
    assert cm.spread_diameter([], center) == 0.0


# --- fit_affine / apply_affine --------------------------------------------------------------


def test_fit_affine_recovers_known_transform_from_exact_points() -> None:
    gaze = [to_raw(t) for t in TARGETS]
    coeffs = cm.fit_affine(gaze, TARGETS)
    _assert_coeffs_close(coeffs, TRUE_AFFINE, tol=1e-6)


def test_fit_affine_needs_three_points_and_matching_lengths() -> None:
    gaze = [to_raw(t) for t in TARGETS]
    assert cm.fit_affine(gaze[:2], TARGETS[:2]) is None
    assert cm.fit_affine(gaze[:4], TARGETS[:3]) is None


def test_fit_affine_weights_reduce_influence_of_a_bad_point() -> None:
    gaze = [to_raw(t) for t in TARGETS]
    gaze[4] = (gaze[4][0] + 120.0, gaze[4][1] - 80.0)  # centre point badly measured

    unweighted = cm.fit_affine(gaze, TARGETS)
    weights = [60.0] * len(TARGETS)
    weights[4] = 1.0  # few samples collected on the bad point
    weighted = cm.fit_affine(gaze, TARGETS, weights)

    def max_error_on_good_points(coeffs: dict[str, float] | None) -> float:
        assert coeffs is not None
        return max(
            math.hypot(*(a - b for a, b in zip(cm.apply_affine(g, coeffs), t)))
            for i, (g, t) in enumerate(zip(gaze, TARGETS))
            if i != 4
        )

    assert max_error_on_good_points(weighted) < max_error_on_good_points(unweighted) / 5


def test_apply_affine_without_coefficients_is_identity() -> None:
    assert cm.apply_affine((12.0, 34.0), None) == (12.0, 34.0)
    assert cm.apply_affine((12.0, 34.0), {}) == (12.0, 34.0)


def test_apply_affine_computes_the_linear_map() -> None:
    coeffs = {"a0": 1.0, "a1": 2.0, "a2": 3.0, "b0": 4.0, "b1": 5.0, "b2": 6.0}
    assert cm.apply_affine((10.0, 100.0), coeffs) == (321.0, 654.0)


def test_full_pipeline_recovers_transform_from_noisy_samples_with_outliers(
    make_samples: Callable[..., list[dict[str, float]]],
) -> None:
    """Samples → geometric median per target → weighted fit, as process_calibration_data does."""
    centers, weights = [], []
    for target in TARGETS:
        valid = cm.valid_xy(make_samples(to_raw(target), n=60, noise=5.0, outliers=10))
        centers.append(cm.geometric_median(valid))
        weights.append(float(len(valid)))

    coeffs = cm.fit_affine(centers, TARGETS, weights)

    assert coeffs is not None
    for target, center in zip(TARGETS, centers):
        cx, cy = cm.apply_affine(center, coeffs)
        assert math.hypot(cx - target[0], cy - target[1]) < 5.0


# --- timing metrics -------------------------------------------------------------------------


def test_trend_needs_at_least_four_values() -> None:
    assert cm._trend_ms([100.0, 200.0, None, 300.0]) is None


def test_trend_is_positive_when_fixation_slows_down() -> None:
    assert cm._trend_ms([200.0, 220.0, 400.0, 420.0]) == pytest.approx(200.0)


def test_timing_metrics_excludes_skipped_points_from_completion_time() -> None:
    points = [
        {"time_to_fixation_ms": 200.0, "time_to_complete_ms": 1000.0},
        {"time_to_fixation_ms": 300.0, "time_to_complete_ms": 1200.0},
        {"time_to_fixation_ms": None, "time_to_complete_ms": 9000.0, "skipped": True},
    ]
    result = cm.timing_metrics(points)
    assert result["time_to_fixation_median_ms"] == pytest.approx(250.0)
    assert result["time_to_complete_median_ms"] == pytest.approx(1100.0)
    assert result["time_to_fixation_trend_ms"] is None


# --- calibration_metrics --------------------------------------------------------------------


def _calibration_point(target: tuple[float, float], spread: float) -> dict:
    gx, gy = to_raw(target)
    return {
        "result": {
            "targetX": target[0],
            "targetY": target[1],
            "averageGazeX": gx,
            "averageGazeY": gy,
            "gaze_spread_diameter": spread,
        }
    }


def test_calibration_metrics_summarises_completed_points() -> None:
    points = [_calibration_point(t, spread=10.0 + i) for i, t in enumerate(TARGETS[:5])]
    points.append({"result": None, "skipped": True})

    result = cm.calibration_metrics(points, TRUE_AFFINE, screen_height=1000.0)

    assert result["points_total"] == 6
    assert result["points_completed"] == 5
    assert result["stability_median_px"] == pytest.approx(12.0)
    assert result["stability_median_pct"] == pytest.approx(1.2)
    assert result["fit_residual_median_px"] == pytest.approx(0.0, abs=1e-6)


def test_calibration_metrics_without_coefficients_or_screen_height() -> None:
    points = [_calibration_point(t, spread=10.0) for t in TARGETS[:3]]
    result = cm.calibration_metrics(points, None, screen_height=None)
    assert result["fit_residual_median_px"] is None
    assert result["stability_median_pct"] is None


# --- calibration tests (accuracy) -----------------------------------------------------------


def test_process_test_point_returns_none_when_skipped_or_empty() -> None:
    assert cm.process_test_point({"skipped": True, "samples": [{"x": 1, "y": 1}]}, None) is None
    assert cm.process_test_point({"samples": [{"x": None, "y": 1}]}, None) is None


def test_process_test_point_corrects_raw_samples_with_the_calibration(
    make_samples: Callable[..., list[dict[str, float]]],
) -> None:
    target = (960.0, 540.0)
    point = {
        "targetX": target[0],
        "targetY": target[1],
        "samples": make_samples(to_raw(target), n=50, noise=3.0, outliers=5),
    }

    corrected = cm.process_test_point(point, TRUE_AFFINE)
    uncorrected = cm.process_test_point(point, None)

    assert corrected is not None and uncorrected is not None
    assert corrected["sampleCount"] == 50
    assert corrected["error_px"] < 3.0
    assert uncorrected["error_px"] > 20.0
    assert corrected["offsetX"] == pytest.approx(corrected["gazeX"] - target[0])


def test_test_metrics_reports_median_and_max_accuracy() -> None:
    points = [
        {"result": {"error_px": 10.0, "gaze_spread_diameter": 4.0}},
        {"result": {"error_px": 20.0, "gaze_spread_diameter": 6.0}},
        {"result": {"error_px": 60.0, "gaze_spread_diameter": 8.0}},
        {"result": None, "skipped": True},
    ]
    result = cm.test_metrics(points, screen_height=1000.0)
    assert result["points_completed"] == 3
    assert result["accuracy_median_px"] == pytest.approx(20.0)
    assert result["accuracy_max_px"] == pytest.approx(60.0)
    assert result["accuracy_max_pct"] == pytest.approx(6.0)
    assert result["stability_median_px"] == pytest.approx(6.0)


def test_test_metrics_with_no_completed_point() -> None:
    result = cm.test_metrics([{"result": None}], screen_height=1000.0)
    assert result["accuracy_median_px"] is None
    assert result["accuracy_max_px"] is None
