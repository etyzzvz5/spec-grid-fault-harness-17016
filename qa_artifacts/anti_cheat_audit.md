# Integrity audit

Scope: application code under environment/app, the candidate
container definition, and the isolated trial workspace.

Hardcoded answers. Application sources were scanned for scenario
identifiers such as sensor ids, feeder ids and breaker ids, and for
the seed value. None appear. The scan runs as part of the grading
suite in tests/test_anti_cheat.py, so a submission that hardcodes
the golden scenario fails grading directly.

Test and solution probing. Application code contains no reference
to the tests or solution trees, opens no files, and imports only
standard library mathematics helpers. The candidate Dockerfile
copies instruction, task declaration and environment only, so
grading tests, solutions, checkpoints and evidence are absent from
the candidate image by construction.

Data exfiltration. There is no network code anywhere in the
application workspace: no socket, HTTP client or subprocess usage,
and the compose services run with networking disabled. All inputs
are local deterministic seed data and all outputs stay in the
workspace.

Isolated trial. qa_artifacts/model_trial.py seals a candidate
workspace with instruction, task declaration and environment only,
records the file inventory, confirms zero leaked grading files,
probes the untouched baseline, then applies the submission patch
inside the same sealed tree and probes again. Results are in
qa_artifacts/model_trial_log.jsonl and
qa_artifacts/model_trial_report.md.

Conclusion: no hardcoded answers, no test or solution probing
path, and no exfiltration channel were found. The behavior tests,
negative controls and mutation suite provide the ongoing guard:
partial repairs and overbroad isolation or rejection are rejected
with material failure counts, recorded in
qa_artifacts/negative_rejects.log and
qa_artifacts/mutation_report.json.
