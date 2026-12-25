# Pre-execution qualification record

## Runtime qualification

On Jetson aarch64, the pinned `build.sh` completed with exit 0. It verified
source digests and compiled the trace driver, dual screen, baseline,
gradient-only, combined-tolerance, domain checker and seed contract. Toolchain
and exact generated-source/executable hashes are in `BUILD_TOOLCHAIN.txt` and
`EXECUTABLE_SHA256SUMS`.

The final qualification replay independently compared archived audit JSON
byte-for-byte, ran the seven schedule/whole-loop mock tests, ran three frozen
analysis/control tests and executed the native seed contract. All passed. The
native contract printed `verified 72 scheduled IDs and six exclusion
controls`. The actual generated schedule digest is frozen in `PLAN.md`.

The generated stage-source comparison is pinned by `prepare.py` SHA-256 checks
and `build.sh` checks:

- Trace driver, pair-screen implementation, centered solver and base probe
  match their pinned source digests exactly.
- The assembly source is copied byte-for-byte from the pinned continuation.
- The refit driver changes only the two seed ranges in its scratch scorer and
  the two tolerance assignments in the gradient/combined executables.
- The domain checker changes only its accepted fresh seed ranges.
- No production header or source is edited.

Mock qualification is deterministic and does not launch a scientific search.
The only fresh numerical execution is the screen command recorded later in
the process accounting. Compilation is excluded as authorized.

## Initial accounting

`results/process-accounting.jsonl` starts with the measured final
qualification replay (`wait4` process-tree CPU and monotonic wall). The same
audit and harness tests were also run once before the outer meter was
installed; to avoid omitting that authorized duplicate, the final accounting
adds a conservative 6 CPU-second / 6 elapsed-second upper-bound charge for
that earlier call. The native seed contract was exercised during the build as
well as the accounted replay; its unmetered one-time runtime is conservatively
included in the same 6/6 upper bound. Compilation itself is not charged.

## Fixed outputs and stop rules

The output root must not exist before starting `screen.py`. No test run or
pilot dataset is substituted for a scheduled ID. A failed trial stays present
as failed and the screen stops. No calibration/retry, family rebalancing,
threshold alteration, candidate refill or outcome-driven change is allowed.

Scoring inputs and interval witnesses are generated only after the fixed
winner outputs have been created. The controls are offline wrong-law
diagnostics and are never fit or ranked against the candidates.
