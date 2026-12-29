"""Semantic mutation testing against the reference solution.

Each mutant is one targeted edit to the reference patched code,
seven per fault module. A mutant counts as detected when the
behavior test suite fails on it. The report records every mutant,
its module and the failure count it produced.
"""

from __future__ import annotations

import json
from pathlib import Path

from harness_lib import cleanup, make_workspace, run_tests, write_output

APP = "environment/app"

MUTANTS = [
    ("MUT-01", "telemetry", "telemetry.py",
     "RESIDUAL_FLOOR_V = 0.5", "RESIDUAL_FLOOR_V = 50.0"),
    ("MUT-02", "telemetry", "telemetry.py",
     "MAD_FACTOR = 6.0", "MAD_FACTOR = 600.0"),
    ("MUT-03", "telemetry", "telemetry.py",
     "if deviation > threshold:", "if deviation < threshold:"),
    ("MUT-04", "telemetry", "telemetry.py",
     "DRIFT_SLOPE_THRESHOLD = 0.04", "DRIFT_SLOPE_THRESHOLD = 0.4"),
    ("MUT-05", "telemetry", "telemetry.py",
     "and excursion > DRIFT_EXCURSION_V)",
     "and excursion < DRIFT_EXCURSION_V)"),
    ("MUT-06", "telemetry", "telemetry.py",
     "centre = statistics.median(residuals)",
     "centre = max(residuals)"),
    ("MUT-07", "telemetry", "telemetry.py",
     "slope = sum((i - mean_x) * (y - mean_y)",
     "slope = -sum((i - mean_x) * (y - mean_y)"),
    ("MUT-08", "topology", "topology.py",
     "CURRENT_EVIDENCE_A = 2.0", "CURRENT_EVIDENCE_A = 200.0"),
    ("MUT-09", "topology", "topology.py",
     "VOLTAGE_EVIDENCE_KV = 1.0", "VOLTAGE_EVIDENCE_KV = 20.0"),
    ("MUT-10", "topology", "topology.py",
     "if current > CURRENT_EVIDENCE_A:\n        return \"closed\"",
     "if current > CURRENT_EVIDENCE_A:\n        return \"open\""),
    ("MUT-11", "topology", "topology.py",
     "_subtree(feeders, fault_feeder)", "_subtree(feeders, \"F01\")"),
    ("MUT-12", "topology", "topology.py",
     "kept = sorted(known - isolated_set)", "kept = []"),
    ("MUT-13", "topology", "topology.py",
     "parent_of.get(feeder) not in isolated_set",
     "parent_of.get(feeder) in isolated_set"),
    ("MUT-14", "topology", "topology.py",
     "ready.sort(key=lambda fid: (not critical.get(fid, False), fid))",
     "ready.sort(key=lambda fid: (critical.get(fid, False), fid))"),
    ("MUT-15", "switching", "switching.py",
     "PHASE_LIMIT_DEG = 10.0", "PHASE_LIMIT_DEG = 90.0"),
    ("MUT-16", "switching", "switching.py",
     "FREQ_LIMIT_HZ = 0.2", "FREQ_LIMIT_HZ = 2.0"),
    ("MUT-17", "switching", "switching.py",
     "VOLTAGE_LIMIT_PCT = 5.0", "VOLTAGE_LIMIT_PCT = 50.0"),
    ("MUT-18", "switching", "switching.py",
     "MIN_RIDE_MINUTES = 5.0", "MIN_RIDE_MINUTES = 0.0"),
    ("MUT-19", "switching", "switching.py",
     "supplied = (battery_kw >= critical_load_kw",
     "supplied = (battery_kw >= 0"),
    ("MUT-20", "switching", "switching.py",
     "return diff - 180.0", "return diff"),
    ("MUT-21", "switching", "switching.py",
     "\"verify_sync\", \"close_tie_breaker\"",
     "\"close_tie_breaker\", \"verify_sync\""),
    ("MUT-22", "reserve", "reserve.py",
     "MARGIN_FRACTION = 0.02", "MARGIN_FRACTION = 0.20"),
    ("MUT-23", "reserve", "reserve.py",
     "quantile=0.9", "quantile=0.5"),
    ("MUT-24", "reserve", "reserve.py",
     "return round(error_term + margin_term, 4)",
     "return round(error_term - margin_term, 4)"),
    ("MUT-25", "reserve", "reserve.py",
     "\"alert\": float(available_mw) < required,",
     "\"alert\": float(available_mw) > required,"),
    ("MUT-26", "reserve", "reserve.py",
     "return round(statistics.fmean(",
     "return round(-statistics.fmean("),
    ("MUT-27", "reserve", "reserve.py",
     "+ forecast_bias(forecast_errors_mw), 4)",
     "- forecast_bias(forecast_errors_mw), 4)"),
    ("MUT-28", "reserve", "reserve.py",
     "shortfall = max(0.0, required - float(available_mw))",
     "shortfall = max(0.0, float(available_mw) - required)"),
]


def run_mutants():
    records = []
    for mutant_id, module, filename, old, new in MUTANTS:
        workspace = make_workspace("reference.patch")
        try:
            target = workspace / APP / filename
            text = target.read_text(encoding="utf-8")
            if text.count(old) != 1:
                raise RuntimeError(
                    "%s anchor count %d" % (mutant_id, text.count(old)))
            target.write_text(text.replace(old, new), encoding="utf-8")
            result = run_tests(workspace)
            detected = result["exit_code"] != 0
            records.append({
                "id": mutant_id,
                "module": module,
                "detected": detected,
                "failures": result["failures"],
                "errors": result["errors"],
                "ran": result["ran"],
            })
        finally:
            cleanup(workspace)
    detected_count = sum(1 for r in records if r["detected"])
    by_module = {}
    for record in records:
        bucket = by_module.setdefault(
            record["module"], {"total": 0, "detected": 0})
        bucket["total"] += 1
        bucket["detected"] += 1 if record["detected"] else 0
    report = {
        "mutants_total": len(records),
        "mutants_detected": detected_count,
        "detection_rate": round(detected_count / len(records), 4),
        "by_module": by_module,
        "mutants": records,
    }
    write_output("mutation_report.json",
                 json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


if __name__ == "__main__":
    summary = run_mutants()
    print("mutants detected %d/%d rate=%.4f" % (
        summary["mutants_detected"], summary["mutants_total"],
        summary["detection_rate"]))
