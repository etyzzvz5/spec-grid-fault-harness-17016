# Reproduce the verification evidence

From the repository root, offline, with Python 3.12:

Run `bash qa_artifacts/verify_all.sh` and then
`sha256sum -c qa_artifacts/checksums.sha256`. Both must exit 0.

The full run checks the required layout and double run digest,
baseline failure against reference and alternative success,
mutation detection and negative control rejection, milestone
checkpoint replay, the isolated model trial, and the SPDX scan,
then regenerates the checksum manifest over the final tree.

Single clauses run as `bash qa_artifacts/verify_all.sh ac1`
through `ac6`. Aliases: `alt` for the alternative solution check,
`mutation`, `milestones`, `trial` and `license`.

Container route: `docker compose build` builds the candidate image
from python:3.12-slim with no network and no package installs.
`docker compose run --rm app` prints the seed shape counts and
digest. `docker compose run --rm verifier` runs the full check
suite inside the slim image with networking disabled. The patch
applier is pure Python, so verification needs no git or patch
binary in the container.

Evidence files land in qa_artifacts: baseline_nop.log,
oracle_verified.log, alt_verified.log, negative_rejects.log,
mutation_report.json, milestones_report.json,
checkpoint_replay.txt, model_trial_log.jsonl,
model_trial_report.md, spdx_scan.txt, spdx_inventory.json,
repro_digest.txt, state_digest.json and checksums.sha256.
