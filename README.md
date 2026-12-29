# spec-grid-fault-harness

Harbor task environment for energy dispatch fault diagnosis and
recovery. A campus microgrid dispatch desk faces four coupled
faults: feeder telemetry drift polluting the state estimate,
breaker telemetry disagreeing with the real topology, island
reconnection closing without sync checks, and reserve capacity that
ignores forecast error. The candidate repairs the four modules under
`environment/app/` so diagnosis is accurate, isolation does not cut
healthy feeders, reconnection never closes out of sync, reserve
tracks observed error, and critical load stays supplied.

## Layout

`instruction.md` and `task.yaml` declare the task. `environment/`
holds the application workspace and the deterministic seed script.
`solution/` holds the reference patch, a distinct alternative patch,
and a pure Python patch applier so no git or patch binary is needed
in a bare slim container. `tests/` holds behavior only grading
tests. `milestones/` and `checkpoints/` hold the M1 to M4 breakdown,
dependency graph and checkpoint states. `qa_artifacts/` holds the
verification entrypoint and every generated evidence log.
`docs/LICENSE_PROVENANCE.md` records origin and licensing.

## Verify

Run `bash qa_artifacts/verify_all.sh` and then
`sha256sum -c qa_artifacts/checksums.sha256`. Both must exit 0.
Individual clauses run as `bash qa_artifacts/verify_all.sh ac1`
through `ac6`, with aliases `alt`, `mutation`, `milestones`,
`trial` and `license`.

The candidate container builds with `docker compose build` and runs
offline with `docker compose run --rm app`. The verifier service
runs the full check suite inside `python:3.12-slim` with networking
disabled.

All code and synthetic data are original, standard library only,
MIT licensed, with an explicit grant for AI model training,
evaluation and modification. See `docs/LICENSE_PROVENANCE.md`.
