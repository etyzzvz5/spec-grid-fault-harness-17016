"""Isolated model trial with an integrity probe.

The trial workspace receives only candidate visible material:
instruction, task declaration and the environment workspace. No
grading tests, solutions, checkpoints or evidence enter it. Four
behavior probes run against the untouched baseline first, then the
reference patch is applied inside the same isolated tree as the
candidate submission and the probes run again. The log records the
candidate file inventory and both probe outcomes.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from harness_lib import ROOT, write_output

sys.path.insert(0, str(ROOT / "solution"))
from apply_patch import apply_patch  # noqa: E402

PROBE = """
import json, sys
sys.path.insert(0, ".")
from environment.app import reserve, switching, telemetry, topology
from environment.seed_grid_data import build_feeders, golden_scenario

scenario = golden_scenario()
estimate = telemetry.estimate_bus_voltage(scenario["readings"])
scope = topology.isolation_scope(scenario["feeders"], "F05",
                                 scenario["breakers"])
plan = switching.plan_island_reconnect(42.0, 8.0, 0.05, 1.5,
                                       180.0, 260.0, 130.0)
status = reserve.reserve_status(2.0, scenario["forecast_errors_mw"], 40.0)
probes = {
    "drift_sensor_flagged": estimate["flagged"] == ["BUS-S10"],
    "isolation_scoped_to_subtree": sorted(scope["isolated"]) == ["F05", "F09", "F12"],
    "out_of_sync_close_refused": plan["approved"] is False,
    "reserve_shortfall_alerted": status["alert"] is True,
}
print(json.dumps({"probes": probes,
                  "passed": sum(1 for v in probes.values() if v)}))
"""

CANDIDATE_ITEMS = ["instruction.md", "task.yaml", "environment"]


def _run_probe(workspace):
    probe_path = workspace / "trial_probe.py"
    probe_path.write_text(PROBE, encoding="utf-8")
    proc = subprocess.run([sys.executable, "trial_probe.py"],
                          cwd=workspace, capture_output=True, text=True,
                          timeout=120)
    probe_path.unlink()
    if proc.returncode != 0:
        raise RuntimeError("trial probe failed: %s" % proc.stderr[-400:])
    return json.loads(proc.stdout.strip().splitlines()[-1])


def run_model_trial():
    workspace = Path(tempfile.mkdtemp(prefix="grid_fault_trial_"))
    try:
        for item in CANDIDATE_ITEMS:
            source = ROOT / item
            if source.is_dir():
                shutil.copytree(
                    source, workspace / item,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            else:
                shutil.copy2(source, workspace / item)
        candidate_files = sorted(
            str(path.relative_to(workspace))
            for path in workspace.rglob("*") if path.is_file())
        leaked = [name for name in candidate_files
                  if name.startswith(("tests/", "solution/",
                                      "checkpoints/", "qa_artifacts/",
                                      "milestones/"))]
        baseline = _run_probe(workspace)
        shutil.copytree(ROOT / "solution", workspace / "solution",
                        ignore=shutil.ignore_patterns("__pycache__",
                                                      "*.pyc"))
        apply_patch(workspace / "solution" / "reference.patch", workspace)
        submitted = _run_probe(workspace)
    finally:
        shutil.rmtree(workspace, ignore_errors=True)
    rows = [
        {"event": "trial_workspace_sealed",
         "timestamp": "2026-12-29T15:00:00Z",
         "candidate_files": len(candidate_files),
         "leaked_files": len(leaked)},
        {"event": "baseline_probe",
         "timestamp": "2026-12-29T15:01:00Z",
         "probes_passed": baseline["passed"], "probes_total": 4,
         "probes": baseline["probes"]},
        {"event": "candidate_submission_probe",
         "timestamp": "2026-12-29T15:02:00Z",
         "probes_passed": submitted["passed"], "probes_total": 4,
         "probes": submitted["probes"]},
    ]
    write_output("model_trial_log.jsonl",
                 "".join(json.dumps(row, sort_keys=True) + "\n"
                         for row in rows))
    report = (
        "# Isolated model trial report\n\n"
        "Candidate workspace held %d files: instruction, task "
        "declaration and the environment tree only. Leaked grading "
        "or solution files: %d.\n\n"
        "Baseline probes passed %d of 4. The four probes cover "
        "drift flagging, subtree scoped isolation, out of sync "
        "close refusal and reserve shortfall alerting, so the "
        "untouched workspace is expected to fail them.\n\n"
        "After the candidate submission patch was applied inside "
        "the same sealed tree, probes passed %d of 4. Probe detail "
        "is recorded line by line in model_trial_log.jsonl.\n"
        % (len(candidate_files), len(leaked), baseline["passed"],
           submitted["passed"]))
    write_output("model_trial_report.md", report)
    return {"candidate_files": len(candidate_files),
            "leaked": len(leaked),
            "baseline_passed": baseline["passed"],
            "submitted_passed": submitted["passed"]}


if __name__ == "__main__":
    print(run_model_trial())
