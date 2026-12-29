"""Pure Python unified diff applier.

Applies a git style patch to a workspace tree without invoking any
external binary, so the reference and alternative solutions replay
inside a bare python:3.12-slim container with no network. Context
lines are verified before a hunk is written.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_patch(text):
    files = []
    current = None
    hunk = None
    for line in text.splitlines():
        if line.startswith("diff --git "):
            current = {"path": None, "hunks": []}
            files.append(current)
            hunk = None
        elif line.startswith("+++ b/") and current is not None:
            current["path"] = line[6:].strip()
        elif line.startswith("@@ ") and current is not None:
            match = HUNK_RE.match(line)
            hunk = {"old_start": int(match.group(1)),
                    "new_start": int(match.group(3)),
                    "lines": []}
            current["hunks"].append(hunk)
        elif hunk is not None and line[:1] in (" ", "+", "-", "\\"):
            hunk["lines"].append(line)
    return [f for f in files if f["path"] and f["hunks"]]


def apply_hunks(original_lines, hunks, path):
    lines = list(original_lines)
    offset = 0
    for hunk in hunks:
        old_block = [ln[1:] for ln in hunk["lines"]
                     if ln[:1] in (" ", "-")]
        new_block = [ln[1:] for ln in hunk["lines"]
                     if ln[:1] in (" ", "+")]
        start = hunk["old_start"] - 1 + offset
        if lines[start:start + len(old_block)] != old_block:
            found = None
            for candidate in range(len(lines) - len(old_block) + 1):
                if lines[candidate:candidate + len(old_block)] == old_block:
                    found = candidate
                    break
            if found is None:
                raise ValueError(
                    "context mismatch in %s near line %d"
                    % (path, hunk["old_start"]))
            start = found
        lines[start:start + len(old_block)] = new_block
        offset += len(new_block) - len(old_block)
    return lines


def apply_patch(patch_path, root):
    root = Path(root)
    text = Path(patch_path).read_text(encoding="utf-8")
    changed = []
    for entry in parse_patch(text):
        target = root / entry["path"]
        original = target.read_text(encoding="utf-8").splitlines()
        updated = apply_hunks(original, entry["hunks"], entry["path"])
        target.write_text("\n".join(updated) + "\n", encoding="utf-8")
        changed.append(entry["path"])
    return changed


def main(argv):
    if len(argv) != 3:
        print("usage: apply_patch.py <patch> <workspace root>")
        return 2
    changed = apply_patch(argv[1], argv[2])
    for path in changed:
        print("patched %s" % path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
