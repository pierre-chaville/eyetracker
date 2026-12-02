"""
Pure computations for calibration and calibration tests (no database access).

Metrics (distances in px; ``*_pct`` = % of screen height so screens can be compared):
- stability: per point, 2 × median distance of the samples to their geometric median
  (diameter of the circle holding half of the samples). Lower = steadier gaze.
- time to fixation: per point, time between the target arriving and the first fixation detected
  in the detection zone. A rising trend during a session can indicate tiredness.
- accuracy (tests only): per point, distance between the corrected gaze (geometric median)
  and the target. Summary = median over points.
- fit residual (calibrations only): distance between corrected gaze and target on the calibration
  points themselves — how well the affine model fits the data (optimistic vs. a test).
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from app.utils.logging import get_logger

logger = get_logger(__name__)

Point = Tuple[float, float]


def valid_xy(samples: Iterable[dict]) -> List[Point]:
    """Samples with finite x/y."""
    result: List[Point] = []
    for s in samples or []:
        x, y = s.get("x"), s.get("y")
        if x is None or y is None:
            continue
        try:
            fx, fy = float(x), float(y)
        except (TypeError, ValueError):
            continue
        if math.isfinite(fx) and math.isfinite(fy):
            result.append((fx, fy))
    return result


def geometric_median(points: Sequence[Point]) -> Point:
    """Geometric median (L1 center), robust to outliers; coordinate-wise median as fallback."""
    if not points:
        return 0.0, 0.0
    arr = np.asarray(points, dtype=float)
    fallback = (float(np.median(arr[:, 0])), float(np.median(arr[:, 1])))
    if len(points) < 3:
        return fallback
    try:
        from scipy.optimize import minimize

        result = minimize(
            lambda c: np.sum(np.linalg.norm(arr - c, axis=1)),
            np.asarray(fallback),
            method="BFGS",
        )
        if result.success and np.all(np.isfinite(result.x)):
            return float(result.x[0]), float(result.x[1])
    except Exception as exc:  # ImportError or optimizer failure
        logger.debug("Geometric median fallback to coordinate-wise median: %s", exc)
    return fallback


def spread_diameter(points: Sequence[Point], center: Point) -> float:
    """2 × median distance to center (robust precision / stability indicator)."""
    if not points:
        return 0.0
    distances = [math.hypot(x - center[0], y - center[1]) for x, y in points]
    return float(2.0 * np.median(distances))


def fit_affine(
    gaze: Sequence[Point], targets: Sequence[Point], weights: Optional[Sequence[float]] = None
) -> Optional[Dict[str, float]]:
    """Weighted least squares affine map gaze -> target. Needs at least 3 points."""
    n = len(gaze)
    if n < 3 or len(targets) != n:
        return None
    try:
        A = np.array([[1.0, gx, gy] for gx, gy in gaze])
        bx = np.array([t[0] for t in targets])
        by = np.array([t[1] for t in targets])
        w = np.ones(n) if weights is None else np.asarray(weights, dtype=float)
        if w.sum() > 0:
            w = w / w.sum() * n
        W = np.diag(np.sqrt(w))
        cx, _, _, _ = np.linalg.lstsq(W @ A, W @ bx, rcond=None)
        cy, _, _, _ = np.linalg.lstsq(W @ A, W @ by, rcond=None)
        coeffs = {
            "a0": float(cx[0]), "a1": float(cx[1]), "a2": float(cx[2]),
            "b0": float(cy[0]), "b1": float(cy[1]), "b2": float(cy[2]),
        }
        if not all(math.isfinite(v) for v in coeffs.values()):
            return None
        return coeffs
    except Exception as exc:
        logger.exception("Error calculating affine coefficients: %s", exc)
        return None


def apply_affine(point: Point, coeffs: Optional[Dict[str, float]]) -> Point:
    if not coeffs:
        return point
    x, y = point
    return (
        coeffs["a0"] + coeffs["a1"] * x + coeffs["a2"] * y,
        coeffs["b0"] + coeffs["b1"] * x + coeffs["b2"] * y,
    )


def _median(values: Iterable[Optional[float]]) -> Optional[float]:
    vals = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return float(np.median(vals)) if vals else None


def _pct(px: Optional[float], screen_height: Optional[float]) -> Optional[float]:
    if px is None or not screen_height:
        return None
    return px / screen_height * 100.0


def _trend_ms(values: Sequence[Optional[float]]) -> Optional[float]:
    """Median of the second half minus median of the first half (ms). > 0 = slower over time."""
    vals = [v for v in values if v is not None]
    if len(vals) < 4:
        return None
    half = len(vals) // 2
    first, second = _median(vals[:half]), _median(vals[-half:])
    if first is None or second is None:
        return None
    return second - first


def timing_metrics(points: Sequence[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    ttf = [p.get("time_to_fixation_ms") for p in points]
    ttc = [p.get("time_to_complete_ms") for p in points if not p.get("skipped")]
    return {
        "time_to_fixation_median_ms": _median(ttf),
        "time_to_fixation_trend_ms": _trend_ms(ttf),
        "time_to_complete_median_ms": _median(ttc),
    }


def calibration_metrics(
    points: Sequence[Dict[str, Any]],
    coeffs: Optional[Dict[str, float]],
    screen_height: Optional[float],
) -> Dict[str, Any]:
    """Summary metrics of a calibration run. ``points`` items carry an optional ``result``."""
    done = [p for p in points if p.get("result")]
    stabilities = [p["result"].get("gaze_spread_diameter") for p in done]
    residuals = []
    for p in done:
        r = p["result"]
        cx, cy = apply_affine((r["averageGazeX"], r["averageGazeY"]), coeffs)
        residuals.append(math.hypot(cx - r["targetX"], cy - r["targetY"]))
    stability_px = _median(stabilities)
    residual_px = _median(residuals) if coeffs else None
    return {
        "points_total": len(points),
        "points_completed": len(done),
        "stability_median_px": stability_px,
        "stability_median_pct": _pct(stability_px, screen_height),
        "fit_residual_median_px": residual_px,
        "fit_residual_median_pct": _pct(residual_px, screen_height),
        **timing_metrics(points),
    }


def process_test_point(point: Dict[str, Any], coeffs: Optional[Dict[str, float]]) -> Optional[Dict[str, Any]]:
    """Correct raw samples with the calibration and measure accuracy / stability for one target."""
    raw = valid_xy(point.get("samples") or [])
    if point.get("skipped") or not raw:
        return None
    corrected = [apply_affine(p, coeffs) for p in raw]
    center = geometric_median(corrected)
    tx, ty = float(point["targetX"]), float(point["targetY"])
    return {
        "gazeX": center[0],
        "gazeY": center[1],
        "offsetX": center[0] - tx,
        "offsetY": center[1] - ty,
        "error_px": math.hypot(center[0] - tx, center[1] - ty),
        "gaze_spread_diameter": spread_diameter(corrected, center),
        "sampleCount": len(corrected),
    }


def test_metrics(points: Sequence[Dict[str, Any]], screen_height: Optional[float]) -> Dict[str, Any]:
    done = [p for p in points if p.get("result")]
    accuracy_px = _median(p["result"]["error_px"] for p in done)
    stability_px = _median(p["result"]["gaze_spread_diameter"] for p in done)
    errors = [p["result"]["error_px"] for p in done]
    return {
        "points_total": len(points),
        "points_completed": len(done),
        "accuracy_median_px": accuracy_px,
        "accuracy_median_pct": _pct(accuracy_px, screen_height),
        "accuracy_max_px": max(errors) if errors else None,
        "accuracy_max_pct": _pct(max(errors), screen_height) if errors else None,
        "stability_median_px": stability_px,
        "stability_median_pct": _pct(stability_px, screen_height),
        **timing_metrics(points),
    }
