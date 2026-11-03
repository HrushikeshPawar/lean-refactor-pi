# About the Lean runtime

Every candidate proof is compiled by Lean, and a Mathlib import is slow. This page explains how the harness keeps compiles fast, why a run compiles one toolchain only, and why a refusal never turns into a slower compile.

## Why a shared service

A cold `lake env lean file.lean` re-imports the libraries and re-elaborates the whole file. A warm Lean language server keeps the imports loaded and re-elaborates from the first changed line, so a check of a new draft takes well under a second once a worker is warm. One v6 campaign measured 0.3 to 0.6 seconds for warm checks.

Model tool calls are one-shot processes, so the servers cannot belong to them. `arena/lean_session.py` runs one service per machine, started on demand by `ensure_service` and reached through a Unix socket named by `ARENA_LEAN_SESSION`. The service owns the language-server workers. It also enforces a machine-wide worker budget: at most 8 model workers, a planning figure of 3 GB per worker, and a 5 GB reserve that must stay free before another worker opens. Only one worker at a time loads its imports, enforced by an `opening` lock.

## Leases and the warm session

A run does not own a server. It leases a workspace on the service with `run_id` and `pid`. The service keeps the toolchain open while any lease or hold names it, and for 120 seconds afterward (`RELEASE_GRACE_S`), so the next run on the same row finds it warm. The service itself exits after 600 seconds with nothing to serve.

The runner calls `stop_lean_session` on every way out of `main`, which releases the lease. A run that never got as far as `init` leaves nothing behind but its session files, and the runner deletes the directory.

Before the model starts, `lean_health.gate` warms at least two workers and compiles the untouched reference proof on the measurement version. The gate then sets the per-check time limit for the run: three times the slowest warm reference check, with a floor of 60 seconds and a cap of 900. The gate exists because of a recorded failure. A v6 campaign ran 5.6 hours with every Lean check timing out, since a cold import on a FUSE-mounted NTFS drive took 128 to 192 seconds against a 180 second limit, and nothing stopped the model from spending ([results history](results-history.md)). During the run, a breaker counts consecutive checks that timed out or could not run Lean. After five, it marks the run `lean_unhealthy`, and the runner stops Pi cleanly.

## The measurement version only

Each benchmark row lists several Lean toolchain versions, and the score includes the share of listed versions on which the proof compiles. A run compiles one version, the measurement version, which is the newest listed version unless `benchmark/derived/measure-versions.json` overrides it for that row. `engine.run_versions` returns that single pair, and `lease_projects` leases that one workspace.

`arena run --all-toolchains` turns this off for a run: it leases and warms every provisioned toolchain of the row, and each new best is compiled on all of them during the run, so the lead agent hears of a failing toolchain at once. The default stays single-version.

The reason is cost and memory. Compiling every version on every draft multiplies Lean time and worker memory by the number of versions, and the single version is what lets two or three lanes share one machine. The scoring text the agents see says it plainly: a run compiles only the measurement version, and submit checks the rest. The consequence is that compatibility is unknown until submit, and a proof that passes in the run can fail on an older toolchain. The cold gate at submit is where that surfaces.

## No cold fallback

When a session is configured and it refuses a check, for lack of memory or a lost worker, `engine.run_lean` raises `LeanInconclusive` and does not compile cold instead. An inconclusive check is never a proof verdict. A cold run in its place would load another copy of Mathlib on a machine that just refused for lack of room, and its result would come from a different path than the rest of the run. The agent sees a message that Lean was not run, with the cause.

The cold path is not gone. It is used on purpose where a slow, independent answer is the point.

- `arena submit` calls `cold_check`, which compiles each chosen proof on every listed toolchain one at a time, and waits for 8 GB of free memory first because one Mathlib build peaks near 8.6 GB.
- The declaration index build, `build_index`, runs its Lean pass cold and once per row and toolchain. After that, every query reads SQLite and uses no Lean.
- A run's background cold verification of finished candidates uses the cold path too, in its own lane that never takes the model's worker.

With no session at all (`--no-lean-session`, used in offline tests), a compile is cold from the start. That is a different mode chosen by the caller, not a fallback after a failure.
