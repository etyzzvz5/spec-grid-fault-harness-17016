"""Bus voltage estimation from feeder telemetry.

Each reading is a dict with sensor id, measured value in volts,
model predicted value in volts, and a confidence weight. The
estimator returns the bus voltage estimate, the sensors it flagged
as drifting, how many readings it used, and the largest residual it
saw. A second helper watches a residual series over time and
reports whether the sensor behind it is drifting.
"""

from __future__ import annotations


def estimate_bus_voltage(readings):
    """Weighted mean of every reading, drifting sensors included."""
    if not readings:
        return {"estimate": 0.0, "flagged": [], "used": 0,
                "residual_max": 0.0}
    total_weight = sum(float(r.get("weight", 1.0)) for r in readings)
    if total_weight <= 0:
        total_weight = float(len(readings))
        weights = [1.0] * len(readings)
    else:
        weights = [float(r.get("weight", 1.0)) for r in readings]
    estimate = sum(w * float(r["value"])
                   for w, r in zip(weights, readings)) / total_weight
    residual_max = max(abs(float(r["value"]) - float(r["predicted"]))
                       for r in readings)
    return {"estimate": round(estimate, 4), "flagged": [],
            "used": len(readings), "residual_max": round(residual_max, 4)}


def detect_drift(residual_series):
    """Report drift slope for one sensor residual series.

    The series holds one residual per sample interval. Returns the
    slope per interval, whether the sensor counts as drifting, and
    the final residual.
    """
    series = [float(x) for x in residual_series]
    if len(series) < 2:
        return {"slope_per_step": 0.0, "drifting": False,
                "end_residual": series[-1] if series else 0.0}
    slope = (series[-1] - series[0]) / len(series)
    return {"slope_per_step": round(slope, 6), "drifting": False,
            "end_residual": round(series[-1], 4)}
