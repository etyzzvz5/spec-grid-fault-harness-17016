"""Deterministic synthetic microgrid data, seed 417016.

Builds twelve feeders, two hundred forty measurement points and a
seventy two hour hourly load history from one fixed seed. Every
value is synthetic. Running the module prints the shape counts and
a digest that must be identical on every run and every machine.
"""

from __future__ import annotations

import hashlib
import json
import random

SEED = 417016

FEEDER_TREE = [
    ("F01", None, False),
    ("F02", "F01", False),
    ("F03", "F01", True),
    ("F04", "F02", False),
    ("F05", "F02", False),
    ("F06", "F03", False),
    ("F07", "F04", False),
    ("F08", "F04", True),
    ("F09", "F05", False),
    ("F10", "F06", False),
    ("F11", "F07", False),
    ("F12", "F09", False),
]


def build_feeders():
    return [{"id": fid, "parent": parent, "critical": critical}
            for fid, parent, critical in FEEDER_TREE]


def build_network(seed=SEED):
    rng = random.Random(seed)
    feeders = build_feeders()
    sensors = []
    for feeder in feeders:
        for index in range(20):
            sensors.append({
                "sensor": "%s-S%02d" % (feeder["id"], index + 1),
                "feeder": feeder["id"],
                "nominal_v": round(398.0 + rng.uniform(-3.0, 3.0), 3),
                "weight": round(rng.uniform(0.6, 1.4), 3),
            })
    hourly = []
    for hour in range(72):
        row = {"hour": hour}
        for feeder in feeders:
            base = 1.1 + 0.55 * ((hour % 24) / 24.0)
            row[feeder["id"]] = round(
                base + rng.uniform(-0.18, 0.18), 4)
        hourly.append(row)
    network = {"seed": seed, "feeders": feeders, "sensors": sensors,
               "hourly_load_mw": hourly}
    blob = json.dumps(network, sort_keys=True,
                      separators=(",", ":")).encode()
    network["digest"] = hashlib.sha256(blob).hexdigest()
    return network


def golden_scenario():
    """One fixed night fault: drift, mismatch, sync wait, shortfall."""
    readings = []
    for index in range(9):
        readings.append({
            "sensor": "BUS-S%02d" % (index + 1),
            "value": 400.0 + (0.12 if index % 2 else -0.1),
            "predicted": 400.0,
            "weight": 1.0,
        })
    readings.append({"sensor": "BUS-S10", "value": 408.6,
                     "predicted": 400.0, "weight": 1.0})
    breakers = [
        {"id": "BR-F02", "feeder": "F02", "reported": "closed",
         "current_a": 132.0, "voltage_kv": 11.0},
        {"id": "BR-F05", "feeder": "F05", "reported": "closed",
         "current_a": 0.0, "voltage_kv": 0.0},
        {"id": "BR-F09", "feeder": "F09", "reported": "open",
         "current_a": 47.0, "voltage_kv": 10.9},
        {"id": "BR-F03", "feeder": "F03", "reported": "closed",
         "current_a": 88.0, "voltage_kv": 11.1},
    ]
    errors = [-2.4, -1.1, 0.4, 1.8, 2.9, 3.6, -0.7, 1.2, 4.4, 2.2,
              -1.9, 0.9, 3.1, 5.2, -0.3, 1.6, 2.7, -2.8, 0.6, 3.9]
    return {
        "readings": readings,
        "breakers": breakers,
        "feeders": build_feeders(),
        "fault_feeder": "F05",
        "critical_feeder": "F03",
        "phase_a_deg": 42.0,
        "phase_b_deg": 8.0,
        "freq_diff_hz": 0.05,
        "voltage_diff_pct": 1.5,
        "critical_load_kw": 180.0,
        "battery_kw": 260.0,
        "battery_kwh": 130.0,
        "forecast_errors_mw": errors,
        "peak_load_mw": 40.0,
        "available_reserve_mw": 2.0,
    }


def main():
    network = build_network()
    print("feeders=%d sensors=%d hours=%d digest=%s" % (
        len(network["feeders"]), len(network["sensors"]),
        len(network["hourly_load_mw"]), network["digest"]))


if __name__ == "__main__":
    main()
