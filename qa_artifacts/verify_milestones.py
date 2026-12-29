"""Milestone DAG, checkpoint and trace verification with replay.

M1 telemetry drift, M2 topology and isolation, M3 island switching,
M4 reserve and end to end dispatch. The dependency graph must be
acyclic, every checkpoint directory must carry its state file, the
trace must use the standard fields, and each milestone test subset
must pass when replayed on the reference solution.
"""

from __future__ import annotations

import json

from harness_lib import ROOT, cleanup, make_workspace, run_tests, write_output

TRACE_FIELDS = {"milestone_id", "timestamp", "wait_ms",
                "input_tokens", "output_tokens"}


def _check_dag(dag):
    nodes = {node["id"]: node for node in dag["milestones"]}
    if sorted(nodes) != ["M1", "M2", "M3", "M4"]:
        raise RuntimeError("milestone ids %s" % sorted(nodes))
    visiting = set()
    visited = set()

    def visit(node_id):
        if node_id in visiting:
            raise RuntimeError("dependency cycle at %s" % node_id)
        if node_id in visited:
            return
        visiting.add(node_id)
        for dependency in nodes[node_id]["depends_on"]:
            if dependency not in nodes:
                raise RuntimeError("unknown dependency %s" % dependency)
            visit(dependency)
        visiting.discard(node_id)
        visited.add(node_id)

    for node_id in nodes:
        visit(node_id)
    return nodes


def verify_milestones():
    dag = json.loads((ROOT / "milestones" / "DAG.json").read_text(
        encoding="utf-8"))
    nodes = _check_dag(dag)
    trace_lines = (ROOT / "milestones" / "trace.jsonl").read_text(
        encoding="utf-8").strip().splitlines()
    trace = [json.loads(line) for line in trace_lines]
    if len(trace) != 4:
        raise RuntimeError("trace rows %d" % len(trace))
    for row in trace:
        if set(row) != TRACE_FIELDS:
            raise RuntimeError("trace fields %s" % sorted(row))
        for field in ("wait_ms", "input_tokens", "output_tokens"):
            if not isinstance(row[field], int) or row[field] < 0:
                raise RuntimeError("trace %s not a non negative int"
                                   % field)
    workspace = make_workspace("reference.patch")
    replay = []
    try:
        for milestone_id in ("M1", "M2", "M3", "M4"):
            node = nodes[milestone_id]
            checkpoint = ROOT / node["checkpoint_dir"]
            state = json.loads((checkpoint / "state.json").read_text(
                encoding="utf-8"))
            if state["milestone_id"] != milestone_id:
                raise RuntimeError("checkpoint state mismatch %s"
                                   % milestone_id)
            if not (checkpoint / "README.md").exists():
                raise RuntimeError("checkpoint readme missing %s"
                                   % milestone_id)
            result = run_tests(workspace, node["test_classes"])
            replay.append({
                "milestone_id": milestone_id,
                "checkpoint_dir": node["checkpoint_dir"],
                "depends_on": node["depends_on"],
                "planned_hours": node["planned_hours"],
                "tests_ran": result["ran"],
                "tests_passed": result["passed"],
                "exit_code": result["exit_code"],
            })
            if result["exit_code"] != 0:
                raise RuntimeError("checkpoint replay failed %s"
                                   % milestone_id)
    finally:
        cleanup(workspace)
    report = {
        "milestones": replay,
        "planned_hours_total": sum(n["planned_hours"]
                                   for n in nodes.values()),
        "trace_rows": len(trace),
        "acyclic": True,
    }
    write_output("milestones_report.json",
                 json.dumps(report, indent=2, sort_keys=True) + "\n")
    lines = ["%s checkpoint=%s ran=%d passed=%d exit=%d\n" % (
        row["milestone_id"], row["checkpoint_dir"], row["tests_ran"],
        row["tests_passed"], row["exit_code"]) for row in replay]
    write_output("checkpoint_replay.txt", "".join(lines))
    return report


if __name__ == "__main__":
    summary = verify_milestones()
    print("milestones replayed", len(summary["milestones"]),
          "planned_hours", summary["planned_hours_total"])
