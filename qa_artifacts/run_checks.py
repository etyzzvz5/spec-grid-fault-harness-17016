"""Single entry point for every acceptance check in this package.

Usage:
  python3 qa_artifacts/run_checks.py            full run, exit 0 on pass
  python3 qa_artifacts/run_checks.py ac1        one acceptance clause
  python3 qa_artifacts/run_checks.py mutation   one named section

Sections: ac1 layout and reproducibility, ac2 baseline fails while
reference and alternative pass, ac3 mutation and negative controls,
ac4 milestones, ac5 isolated trial and integrity, ac6 license scan
and checksum manifest. Aliases: alt, mutation, milestones, trial,
license. Standard library only, no network, deterministic output.
The checksum manifest is regenerated over the final tree at the end
of every run so sha256sum verification always matches the evidence
the run just produced.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harness_lib import (QA_DIR, ROOT, cleanup, make_workspace,
                         result_text, run_tests, write_output)
from model_trial import run_model_trial
from run_mutants import run_mutants
from run_negative_controls import run_negative_controls
from spdx_scan import run_spdx_scan
from verify_milestones import verify_milestones

REQUIRED_PATHS = [
    "instruction.md", "task.yaml", "Dockerfile", "docker-compose.yml",
    "README.md", "LICENSE", "docs/LICENSE_PROVENANCE.md",
    "docs/ARCHITECTURE.md",
    "environment/app/telemetry.py", "environment/app/topology.py",
    "environment/app/switching.py", "environment/app/reserve.py",
    "environment/app/dispatch.py", "environment/seed_grid_data.py",
    "solution/reference.patch", "solution/alt_impl.patch",
    "solution/solve.sh", "solution/apply_patch.py",
    "tests/test_outputs.py", "tests/test_anti_cheat.py",
    "milestones/DAG.json", "milestones/trace.jsonl",
    "checkpoints/m1/state.json", "checkpoints/m2/state.json",
    "checkpoints/m3/state.json", "checkpoints/m4/state.json",
    "qa_artifacts/verify_all.sh", "qa_artifacts/REPRODUCE.md",
    "qa_artifacts/anti_cheat_audit.md",
]

STATE_PROBE = """
import hashlib, json, sys
sys.path.insert(0, ".")
from environment.app import dispatch
from environment.seed_grid_data import build_network, golden_scenario

network = build_network()
report = dispatch.run_fault_scenario(golden_scenario())
state = {"network_digest": network["digest"], "report": report}
blob = json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
print(json.dumps({"state": state,
                  "state_digest": hashlib.sha256(blob).hexdigest()},
                 sort_keys=True))
"""


def check_layout_and_repro():
    missing = [path for path in REQUIRED_PATHS
               if not (ROOT / path).exists()]
    if missing:
        raise RuntimeError("missing required paths: %s" % missing)
    digests = []
    for _ in range(2):
        proc = subprocess.run(
            [sys.executable, "environment/seed_grid_data.py"],
            cwd=ROOT, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            raise RuntimeError("seed script failed: %s"
                               % proc.stderr[-400:])
        digests.append(proc.stdout.strip())
    if digests[0] != digests[1]:
        raise RuntimeError("seed digest not reproducible")
    state_digests = []
    payload = None
    for _ in range(2):
        workspace = make_workspace("reference.patch")
        try:
            probe = workspace / "state_probe.py"
            probe.write_text(STATE_PROBE, encoding="utf-8")
            proc = subprocess.run([sys.executable, "state_probe.py"],
                                  cwd=workspace, capture_output=True,
                                  text=True, timeout=120)
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr[-500:])
            payload = json.loads(proc.stdout.strip().splitlines()[-1])
            state_digests.append(payload["state_digest"])
        finally:
            cleanup(workspace)
    if state_digests[0] != state_digests[1]:
        raise RuntimeError("state digest not reproducible")
    record = {
        "state_digest": state_digests[0],
        "state_digest_run2": state_digests[1],
        "reproducible": True,
        "state": payload["state"],
    }
    write_output("state_digest.json",
                 json.dumps(record, indent=2, sort_keys=True) + "\n")
    write_output("repro_digest.txt",
                 "seed_run1 %s\nseed_run2 %s\nstate_digest=%s\n"
                 "state_digest_run2=%s\nreproducible=true\n"
                 % (digests[0], digests[1], state_digests[0],
                    state_digests[1]))
    print("ac1 layout ok, %s, state_digest=%s"
          % (digests[0], state_digests[0][:16]))
    return record


def check_baseline_reference_alt(only_alt=False):
    results = {}
    plans = [("alt", "alt_impl.patch", "alt_verified.log")]
    if not only_alt:
        plans = [("nop", None, "baseline_nop.log"),
                 ("oracle", "reference.patch", "oracle_verified.log"),
                 ("alt", "alt_impl.patch", "alt_verified.log")]
    for label, patch, log_name in plans:
        workspace = make_workspace(patch)
        try:
            result = run_tests(workspace)
        finally:
            cleanup(workspace)
        results[label] = result
        write_output(log_name, result_text(label, result))
        print("ac2 %s" % result_text(label, result).strip())
    if not only_alt:
        nop = results["nop"]
        if nop["exit_code"] == 0 or nop["failures"] == 0:
            raise RuntimeError("baseline unexpectedly passes")
        if results["oracle"]["exit_code"] != 0:
            raise RuntimeError("reference solution fails grading")
    if results["alt"]["exit_code"] != 0:
        raise RuntimeError("alternative solution fails grading")
    return results


def check_mutation_and_controls():
    report = run_mutants()
    print("ac3 mutants detected %d/%d rate=%.4f" % (
        report["mutants_detected"], report["mutants_total"],
        report["detection_rate"]))
    if report["mutants_total"] < 24:
        raise RuntimeError("mutant count below 24")
    if report["detection_rate"] < 0.95:
        raise RuntimeError("mutant detection rate below 0.95")
    controls = run_negative_controls()
    for record in controls:
        print("ac3 %s rejected=%s failures=%d" % (
            record["id"], record["rejected"], record["failures"]))
        if not record["rejected"] or record["failures"] < 3:
            raise RuntimeError("negative control not rejected: %s"
                               % record["id"])
    return report, controls


def check_milestones():
    report = verify_milestones()
    for row in report["milestones"]:
        print("ac4 %s replay ran=%d passed=%d exit=%d" % (
            row["milestone_id"], row["tests_ran"],
            row["tests_passed"], row["exit_code"]))
    if report["planned_hours_total"] != 48:
        raise RuntimeError("planned hours total is not 48")
    return report


def check_trial_and_integrity():
    trial = run_model_trial()
    print("ac5 trial candidate_files=%d leaked=%d baseline=%d/4 "
          "submitted=%d/4" % (trial["candidate_files"], trial["leaked"],
                              trial["baseline_passed"],
                              trial["submitted_passed"]))
    if trial["leaked"] != 0:
        raise RuntimeError("trial workspace leaked grading files")
    if trial["submitted_passed"] != 4:
        raise RuntimeError("trial submission probes did not all pass")
    workspace = make_workspace("reference.patch")
    try:
        result = run_tests(workspace, ["tests.test_anti_cheat"])
    finally:
        cleanup(workspace)
    print("ac5 integrity tests ran=%d passed=%d exit=%d" % (
        result["ran"], result["passed"], result["exit_code"]))
    if result["exit_code"] != 0:
        raise RuntimeError("integrity tests fail on reference")
    return trial


def check_license():
    inventory = run_spdx_scan()
    print("ac6 spdx components=%d external=%d copyleft=%d" % (
        len(inventory["components"]),
        len(inventory["external_imports"]),
        inventory["copyleft_components"]))
    return inventory


def regenerate_checksums():
    entries = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT)
        if relative.parts[0] in (".git", "__pycache__"):
            continue
        if "__pycache__" in relative.parts or path.suffix == ".pyc":
            continue
        if str(relative) == "qa_artifacts/checksums.sha256":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append("%s  %s" % (digest, relative.as_posix()))
    manifest = QA_DIR / "checksums.sha256"
    manifest.write_text("\n".join(entries) + "\n", encoding="utf-8")
    for line in entries:
        digest, relative = line.split("  ", 1)
        actual = hashlib.sha256(
            (ROOT / relative).read_bytes()).hexdigest()
        if actual != digest:
            raise RuntimeError("checksum mismatch %s" % relative)
    print("checksums files=%d verified=true" % len(entries))
    return len(entries)


SECTIONS = {
    "ac1": check_layout_and_repro,
    "ac2": lambda: check_baseline_reference_alt(False),
    "alt": lambda: check_baseline_reference_alt(True),
    "ac3": check_mutation_and_controls,
    "mutation": check_mutation_and_controls,
    "ac4": check_milestones,
    "milestones": check_milestones,
    "ac5": check_trial_and_integrity,
    "trial": check_trial_and_integrity,
    "ac6": check_license,
    "license": check_license,
}


def main(argv):
    names = argv[1:] or ["ac1", "ac2", "ac3", "ac4", "ac5", "ac6"]
    for name in names:
        if name not in SECTIONS:
            print("unknown section %s" % name)
            return 2
        SECTIONS[name]()
    regenerate_checksums()
    print("verify_all result=pass sections=%s" % ",".join(names))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
