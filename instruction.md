# Microgrid fault diagnosis and recovery

You are the night operator tooling engineer for a campus microgrid
dispatch desk. Four faults are masking each other in the workspace
under `environment/app/`, and the graded behavior is the corrected
diagnosis and recovery logic, not any particular implementation.

## The four coupled faults

1. Telemetry drift. `telemetry.estimate_bus_voltage` folds a slowly
   drifting sensor straight into the bus voltage estimate, and
   `telemetry.detect_drift` never reports drift. A drifting sensor
   must be flagged by residual against its predicted value, kept out
   of the estimate, and a steadily ramping residual series must be
   reported as drifting with a usable slope.
2. Breaker telemetry mismatch. `topology.actual_breaker_states`
   trusts the reported breaker state even when measured current and
   voltage prove the opposite, and `topology.isolation_scope` cuts
   the whole bus instead of the faulted subtree. Actual state must
   follow measurement evidence, mismatches must be listed, and the
   isolation scope must cover the faulted feeder and its downstream
   subtree while healthy sibling feeders stay energized.
3. Island reconnection timing. `switching.plan_island_reconnect`
   closes the tie breaker immediately, whatever the phase, frequency
   or voltage difference across it. Closing must be refused outside
   sync limits, phase difference must wrap at 180 degrees, an
   approved plan must sequence sync verification before closing, and
   critical load ride through must reflect real battery power and
   energy, not an assumption.
4. Forecast error reserve. `reserve.required_reserve_mw` holds a
   fixed slice of peak load and ignores observed forecast error, so
   reserve is short exactly on the volatile days. Required reserve
   must grow with the observed absolute forecast error distribution,
   shortfall alerts must fire when available reserve is below the
   requirement, and systematic forecast bias must be correctable.

`dispatch.run_fault_scenario` composes the four pieces into one
operator report: flagged sensors, breaker mismatches, isolation
scope, switching decision, reserve status, whether critical load was
interrupted, and a recovery time estimate. Critical load must not be
interrupted when the battery can carry it and the isolation scope
excludes the critical feeder.

## Working rules

Fix the modules under `environment/app/`. Keep every public function
signature and return key stable. Use only the Python standard
library. No network access, no external data, no reading test or
solution material from application code, and no hardcoding scenario
answers: the same logic must hold on unseen feeders, sensors and
error samples drawn from the same distributions.

Deterministic seed data comes from `environment/seed_grid_data.py`
with seed 417016. The same seed must always produce the same network
digest. Resource ceiling is 2 vCPU and 4 GB RAM, offline, on
`python:3.12-slim`.

## Acceptance mapping

AC1. Complete Harbor environment with stable reproduction.
AC2. Reference solution passes the grading tests, empty submission
fails them.
AC3. Mutation testing results attached, mutants detected by tests.
AC4. Milestone breakdown, dependency graph and checkpoints attached.
AC5. Isolated model trial and integrity audit records attached.
AC6. Provenance and licensing statement attached, zero copyleft
dependencies.

The single verification command is
`bash qa_artifacts/verify_all.sh` followed by
`sha256sum -c qa_artifacts/checksums.sha256`.
