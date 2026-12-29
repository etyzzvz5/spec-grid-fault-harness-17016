"""Shared helpers for verification workspaces and test runs."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QA_DIR = ROOT / "qa_artifacts"

sys.path.insert(0, str(ROOT / "solution"))
from apply_patch import apply_patch  # noqa: E402

COPY_ITEMS = ["environment", "tests", "solution",
              "instruction.md", "task.yaml"]


def make_workspace(patch_name=None):
    """Fresh temp workspace, optionally with a solution patch applied."""
    workspace = Path(tempfile.mkdtemp(prefix="grid_fault_ws_"))
    for item in COPY_ITEMS:
        source = ROOT / item
        if source.is_dir():
            shutil.copytree(
                source, workspace / item,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(source, workspace / item)
    if patch_name:
        apply_patch(workspace / "solution" / patch_name, workspace)
    return workspace


def cleanup(workspace):
    shutil.rmtree(workspace, ignore_errors=True)


def run_tests(workspace, test_names=None):
    """Run unittest in a workspace and parse the outcome counts."""
    if test_names:
        command = [sys.executable, "-m", "unittest"] + list(test_names)
    else:
        command = [sys.executable, "-m", "unittest", "discover",
                   "-s", "tests"]
    proc = subprocess.run(command, cwd=workspace, capture_output=True,
                          text=True, timeout=300)
    output = proc.stdout + proc.stderr
    ran = 0
    failures = 0
    errors = 0
    match = re.search(r"Ran (\d+) test", output)
    if match:
        ran = int(match.group(1))
    match = re.search(r"FAILED \(([^)]*)\)", output)
    if match:
        detail = match.group(1)
        fail_match = re.search(r"failures=(\d+)", detail)
        error_match = re.search(r"errors=(\d+)", detail)
        failures = int(fail_match.group(1)) if fail_match else 0
        errors = int(error_match.group(1)) if error_match else 0
    return {
        "exit_code": proc.returncode,
        "ran": ran,
        "failures": failures,
        "errors": errors,
        "passed": ran - failures - errors,
        "output": output,
    }


def result_text(label, result):
    return ("%s exit=%d ran=%d passed=%d failures=%d errors=%d\n"
            % (label, result["exit_code"], result["ran"],
               result["passed"], result["failures"], result["errors"]))


def write_output(name, text):
    path = QA_DIR / name
    path.write_text(text, encoding="utf-8")
    return path
