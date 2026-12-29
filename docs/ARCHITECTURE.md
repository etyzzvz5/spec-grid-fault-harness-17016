# Architecture

The workspace models one night fault at a campus microgrid dispatch
desk. Four decision modules sit under `environment/app/`, and a
thin composition layer turns their outputs into a single operator
report. Every module is pure standard library Python with no file,
network or clock access, so behavior is a function of its inputs
only and grading can replay it anywhere.

`telemetry.py` owns bus voltage estimation and drift detection.
Readings carry a model prediction, so residuals separate sensor
drift from real voltage movement. The reference estimator flags
residual outliers against a median absolute deviation scale and
excludes them before the weighted estimate. The alternative uses
iterative reweighting with a hard flag band. Both keep a drifting
sensor out of the estimate while leaving clean readings alone.

`topology.py` owns breaker state evidence, fault isolation and
restoration order. Reported breaker state is treated as a claim and
measured current and voltage as evidence. Isolation is the faulted
feeder subtree, boundary breakers are named for the operator, and
restoration walks parents before children with critical feeders
first among those ready.

`switching.py` owns island reconnection. Phase difference wraps at
180 degrees, closing is refused outside phase, frequency or voltage
sync limits, and an approved plan sequences sync verification
before the closing step. Critical load ride through needs battery
power and stored energy, not either one alone.

`reserve.py` owns reserve sizing from forecast error history.
Required reserve covers a high quantile of absolute error plus a
small peak margin, shortfall alerts compare available reserve
against that requirement, and systematic bias is corrected in the
next forecast.

`dispatch.py` composes the four decisions into the operator
report: flagged sensors, breaker mismatches, isolation scope,
switching decision, reserve status, diagnosis codes, critical load
continuity and recovery minutes. The coupling that makes the task
hard lives here: drift corrupts estimation, telemetry mismatch
corrupts isolation, sync error risks a second trip on recovery,
and forecast error leaves reserve short, so fixing any subset
still leaves the report wrong.

`environment/seed_grid_data.py` builds the deterministic network:
twelve feeders, two hundred forty measurement points and seventy
two hours of synthetic load from seed 417016, plus the fixed golden
fault scenario used by the dispatch tests and the state digest.
