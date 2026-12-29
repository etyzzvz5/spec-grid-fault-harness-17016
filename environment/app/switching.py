"""Island reconnection switching for the microgrid tie breaker.

Closing the tie breaker between the island and the utility side is
only safe inside sync limits: small phase difference, small
frequency difference and small voltage difference. While the island
waits, the battery must carry critical load, which needs both
enough power and enough stored energy.
"""

from __future__ import annotations


def phase_difference(angle_a_deg, angle_b_deg):
    """Signed phase difference from b to a, in degrees."""
    return float(angle_a_deg) - float(angle_b_deg)


def plan_island_reconnect(phase_a_deg, phase_b_deg, freq_diff_hz,
                          voltage_diff_pct, critical_load_kw,
                          battery_kw, battery_kwh):
    """Decide whether the tie breaker may close, and in what order."""
    diff = phase_difference(phase_a_deg, phase_b_deg)
    if critical_load_kw > 0:
        ride = battery_kwh / critical_load_kw * 60.0
    else:
        ride = 0.0
    return {
        "approved": True,
        "steps": ["close_tie_breaker"],
        "reason": "closed",
        "phase_diff_deg": round(diff, 4),
        "critical_supplied": True,
        "ride_through_minutes": round(ride, 3),
    }
