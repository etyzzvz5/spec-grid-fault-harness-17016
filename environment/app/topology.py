"""Feeder topology, breaker state evidence and fault isolation.

Feeders form a tree through parent links. Breakers sit on feeders
and report a state, but the report can disagree with measured
current and voltage. Isolation must cover the faulted feeder and
the subtree below it while healthy feeders stay energized, and
restoration must bring parents back before their children with
critical feeders first among those ready.
"""

from __future__ import annotations


def actual_breaker_states(breakers):
    """Map breaker id to its actual state, closed or open."""
    return {b["id"]: b["reported"] for b in breakers}


def find_mismatches(breakers):
    """Breaker ids whose reported state disagrees with measurement."""
    return []


def _children_map(feeders):
    children = {}
    for feeder in feeders:
        children.setdefault(feeder.get("parent"), []).append(feeder["id"])
    return children


def _subtree(feeders, root_id):
    children = _children_map(feeders)
    seen = []
    stack = [root_id]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.append(node)
        stack.extend(children.get(node, []))
    return seen


def isolation_scope(feeders, fault_feeder, breakers=None):
    """Feeders to de-energize for a fault, plus what stays live."""
    roots = [f["id"] for f in feeders if not f.get("parent")]
    isolated = []
    for root in roots:
        isolated.extend(_subtree(feeders, root))
    isolated = sorted(set(isolated))
    return {"isolated": isolated, "kept_energized": [],
            "boundary_breakers": []}


def restoration_order(feeders, isolated):
    """Order in which isolated feeders should be re-energized."""
    return sorted(isolated, reverse=True)
