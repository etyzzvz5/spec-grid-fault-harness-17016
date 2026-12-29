"""Negative controls: partial or overbroad fixes must be rejected.

Each control starts from the reference solution and then undoes or
distorts one fault repair. The grading suite must fail every
control with a material failure count, which shows the tests
neither wave through partial work nor reward overbroad isolation
or overbroad sensor rejection.
"""

from __future__ import annotations

from pathlib import Path

from harness_lib import (ROOT, cleanup, make_workspace, run_tests,
                         write_output)

APP = "environment/app"


def _revert_module(workspace, filename):
    baseline = (ROOT / APP / filename).read_text(encoding="utf-8")
    (workspace / APP / filename).write_text(baseline, encoding="utf-8")


def _replace(workspace, filename, old, new):
    target = workspace / APP / filename
    text = target.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise RuntimeError("anchor count %d for %s"
                           % (text.count(old), filename))
    target.write_text(text.replace(old, new), encoding="utf-8")


CONTROLS = [
    ("NC-1", "topology repair omitted, other three kept",
     lambda ws: _revert_module(ws, "topology.py")),
    ("NC-2", "switching repair omitted, other three kept",
     lambda ws: _revert_module(ws, "switching.py")),
    ("NC-3", "drift rejection band far too narrow",
     lambda ws: _replace(
         ws, "telemetry.py",
         "threshold = max(RESIDUAL_FLOOR_V, MAD_FACTOR * 1.4826 * mad)",
         "threshold = 0.01")),
    ("NC-4", "isolation widened to the whole network",
     lambda ws: _replace(
         ws, "topology.py",
         "isolated = sorted(set(_subtree(feeders, fault_feeder)))",
         "isolated = sorted(known)")),
    ("NC-5", "reserve repair omitted, other three kept",
     lambda ws: _revert_module(ws, "reserve.py")),
]


def run_negative_controls():
    records = []
    lines = []
    for control_id, description, mutate in CONTROLS:
        workspace = make_workspace("reference.patch")
        try:
            mutate(workspace)
            result = run_tests(workspace)
            rejected = result["exit_code"] != 0
            records.append({
                "id": control_id,
                "description": description,
                "rejected": rejected,
                "failures": result["failures"],
                "errors": result["errors"],
                "ran": result["ran"],
                "exit_code": result["exit_code"],
            })
            lines.append(
                "%s exit=%d ran=%d failures=%d errors=%d rejected=%s %s\n"
                % (control_id, result["exit_code"], result["ran"],
                   result["failures"], result["errors"],
                   str(rejected).lower(), description))
        finally:
            cleanup(workspace)
    write_output("negative_rejects.log", "".join(lines))
    return records


if __name__ == "__main__":
    for record in run_negative_controls():
        print(record["id"], "rejected", record["rejected"],
              "failures", record["failures"])
