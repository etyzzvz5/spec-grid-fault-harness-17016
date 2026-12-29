"""Operator report composing diagnosis and recovery decisions."""

from __future__ import annotations

from . import reserve, switching, telemetry, topology


def run_fault_scenario(scenario):
    """Run one fault scenario through the four decision modules.

    The scenario dict carries readings, breakers, feeders, the
    faulted and critical feeder ids, sync measurements, battery
    figures, forecast error samples, peak load and available
    reserve. The report keeps every intermediate decision so the
    operator can audit why each action was chosen.
    """
    estimate = telemetry.estimate_bus_voltage(scenario["readings"])
    mismatches = topology.find_mismatches(scenario["breakers"])
    scope = topology.isolation_scope(
        scenario["feeders"], scenario["fault_feeder"],
        scenario["breakers"])
    plan = switching.plan_island_reconnect(
        scenario["phase_a_deg"], scenario["phase_b_deg"],
        scenario["freq_diff_hz"], scenario["voltage_diff_pct"],
        scenario["critical_load_kw"], scenario["battery_kw"],
        scenario["battery_kwh"])
    status = reserve.reserve_status(
        scenario["available_reserve_mw"],
        scenario["forecast_errors_mw"], scenario["peak_load_mw"])

    diagnosis = []
    if estimate["flagged"]:
        diagnosis.append("telemetry_drift")
    if mismatches:
        diagnosis.append("breaker_telemetry_mismatch")
    if not plan["approved"]:
        diagnosis.append("reconnect_out_of_sync")
    if status["alert"]:
        diagnosis.append("reserve_shortfall")

    critical_cut = scenario["critical_feeder"] in scope["isolated"]
    critical_interrupted = bool(
        critical_cut or not plan["critical_supplied"])
    recovery = 12.0 + 3.0 * len(scope["isolated"])
    if not plan["approved"]:
        recovery += 18.0
    if status["alert"]:
        recovery += 6.0

    return {
        "voltage_estimate": estimate["estimate"],
        "flagged_sensors": list(estimate["flagged"]),
        "breaker_mismatches": list(mismatches),
        "isolated_feeders": list(scope["isolated"]),
        "kept_energized": list(scope["kept_energized"]),
        "boundary_breakers": list(scope["boundary_breakers"]),
        "restoration_order": topology.restoration_order(
            scenario["feeders"], scope["isolated"]),
        "switching_approved": plan["approved"],
        "switching_steps": list(plan["steps"]),
        "reserve_required_mw": status["required_mw"],
        "reserve_alert": status["alert"],
        "diagnosis": diagnosis,
        "critical_interrupted": critical_interrupted,
        "recovery_minutes": round(recovery, 3),
    }
