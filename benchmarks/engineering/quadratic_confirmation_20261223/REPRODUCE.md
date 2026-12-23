# Reproduction

Run from the repository root on a machine with GCC, Python 3, and enough free time for 1,120 serial 10-CPU-second searches. The measured target was AArch64 Jetson with GCC 13.3.0; CPU totals can vary across machines. The frozen workload/schedule/settings must not be changed.

```sh
set -eu
task=benchmarks/engineering/quadratic_confirmation_20261223
mkdir -p /tmp/genetik-quadratic-confirmation

# Check frozen schedule and prior evidence.
sha256sum "$task/confirmation_schedule.tsv"
test "$(sha256sum "$task/confirmation_schedule.tsv" | cut -d' ' -f1)" = \
  733799ebb383af02cbe28dd96944855f802a08356ccc3e2dcc966362e40d9b68

# Build the exact standalone search driver in strict optimized mode.
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik "$task/quadratic_confirmation_driver.cpp" \
  -o /tmp/genetik-quadratic-confirmation/driver
sha256sum /tmp/genetik-quadratic-confirmation/driver

# Run each frozen row once, in frozen schedule order. The runner fsyncs each
# completed row and only resumes a validated prefix if interrupted.
taskset -c 0 python3 "$task/run_confirmation.py" \
  --driver /tmp/genetik-quadratic-confirmation/driver \
  --schedule "$task/confirmation_schedule.tsv" \
  --output "$task/results/confirmation_runs.tsv"

# Validate row identities, exact schedule binding, loss/work/resource ceilings.
python3 "$task/verify_confirmation.py" \
  "$task/confirmation_schedule.tsv" "$task/results/confirmation_runs.tsv"

# Independently reconstruct and score selected, baseline, and refit expressions.
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik "$task/independent_score_replay.cpp" \
  -o /tmp/genetik-quadratic-confirmation/score-replay
/tmp/genetik-quadratic-confirmation/score-replay \
  "$task/results/confirmation_runs.tsv" \
  "$task/results/independent_score_replay.tsv"

# Re-run exact polynomial classification, paired tests, intervals, summaries,
# and each frozen criterion. This does not execute searches.
python3 "$task/analyze_confirmation.py" "$task"
```

The raw `confirmation_runs.tsv` is an immutable evidence artifact after the full run; do not overwrite or regenerate it when repeating analysis. `verify_confirmation.py` requires exact schedule-row identity and does not permit replacing failures or changing seeds. `analyze_confirmation.py` checks the independent score replay against the driver outputs and fails if selected scores disagree.

## Earlier offline reproduction

The earlier 70-pair screen and offline refit are development evidence, not part of this fresh confirmation. The archived verifier was run as recorded in `results/offline_refit_reproduction.txt`. To reproduce that offline comparison, use the commands in the retained audit report and the pinned audit source at `a6e415647d02e46ab64edd87e81fc60538444da3` (fetch it first if unavailable). It is not necessary to repeat the offline calculation to verify the fresh 1,120 rows.

## Provenance

- Assignment commit: `8aeb32af2f716dbf6126353c4bfc6a60dfac0c72`.
- Main implementation used: `af87452c95fe24a72ca93553be9a0dd29b75bac8`.
- Previous audit source: `a6e415647d02e46ab64edd87e81fc60538444da3`.
- Pre-outcome protocol freeze: `aaccda5df64fe40e3e9130984072f82c1a28b659`.
- Schedule digest: `733799ebb383af02cbe28dd96944855f802a08356ccc3e2dcc966362e40d9b68`.
- Primary records were locked in `785401b1b2951d9643fee9019c33f44466661f9e` before final analysis artifacts were generated.

Compiler settings and source hashes are in `PREPARATION.md` and `results/build_sha256.txt`. The recorded output TSVs are sanitized synthetic engineering data; they contain no sealed or external assessment data.
