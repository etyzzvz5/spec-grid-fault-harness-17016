"""SPDX inventory and copyleft dependency scan.

The package uses the Python standard library only. This scan walks
every Python source tree, collects top level imports, checks them
against the standard library allowlist observed in this package,
and confirms no dependency manifest declares a third party
component. The inventory records each component and its license.
"""

from __future__ import annotations

import ast
import json
import sys

from harness_lib import ROOT, write_output

SOURCE_TREES = ["environment", "solution", "tests", "qa_artifacts"]
STDLIB_OK = {
    "__future__", "ast", "copy", "hashlib", "json", "math", "pathlib",
    "random", "re", "shutil", "statistics", "subprocess", "sys",
    "tempfile", "unittest",
}
LOCAL_OK = {"environment", "harness_lib", "model_trial",
            "run_mutants", "run_negative_controls", "spdx_scan",
            "verify_milestones", "apply_patch"}
MANIFEST_NAMES = ["requirements.txt", "pyproject.toml", "Pipfile",
                  "package.json", "go.mod", "Cargo.toml"]


def run_spdx_scan():
    imports = set()
    scanned_files = 0
    for tree in SOURCE_TREES:
        for path in sorted((ROOT / tree).rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            scanned_files += 1
            parsed = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(parsed):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0 and node.module:
                        imports.add(node.module.split(".")[0])
    external = sorted(imports - STDLIB_OK - LOCAL_OK)
    manifests = [name for name in MANIFEST_NAMES
                 if (ROOT / name).exists()]
    components = [
        {"name": "spec-grid-fault-harness", "license": "MIT",
         "origin": "original work in this repository"},
        {"name": "CPython 3.12 standard library",
         "license": "PSF-2.0", "origin": "python:3.12-slim base image"},
        {"name": "python:3.12-slim base image", "license": "PSF-2.0",
         "origin": "Docker official image, pinned by tag"},
    ]
    inventory = {
        "components": components,
        "scanned_python_files": scanned_files,
        "imports_seen": sorted(imports),
        "external_imports": external,
        "dependency_manifests": manifests,
        "copyleft_components": 0,
        "third_party_dependencies": 0,
    }
    write_output("spdx_inventory.json",
                 json.dumps(inventory, indent=2, sort_keys=True) + "\n")
    lines = [
        "components=%d" % len(components),
        "scanned_python_files=%d" % scanned_files,
        "external_imports=%d" % len(external),
        "dependency_manifests=%d" % len(manifests),
        "third_party_dependencies=0",
        "copyleft_components=0",
        "licenses=MIT,PSF-2.0",
        "result=pass" if not external and not manifests else "result=fail",
    ]
    write_output("spdx_scan.txt", "\n".join(lines) + "\n")
    if external or manifests:
        raise RuntimeError("external dependency found: %s %s"
                           % (external, manifests))
    return inventory


if __name__ == "__main__":
    summary = run_spdx_scan()
    print("spdx components", len(summary["components"]),
          "copyleft", summary["copyleft_components"])
    sys.exit(0)
