# Reproduction and integrity

All paths below are local variables. Use pinned read-only worktrees for the three evidence inputs and a fresh scratch directory. The pinned source branch and expected commits are in `PLAN.md`.

```bash
set -euo pipefail
D="$PWD/benchmarks/engineering/nonlinear_domain_selection_20261225"
G=/path/to/nonlinear-gradient-confirmation-worktree
C=/path/to/nonlinear-full-pool-continuation-worktree
T=/path/to/nonlinear-coefficient-tolerance-worktree
B=$(mktemp -d)
g="$G/benchmarks/engineering/nonlinear_gradient_confirmation_20261225"
c="$C/benchmarks/engineering/nonlinear_full_pool_replay_20261224"
t="$T/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225"

# Exact source/schedule staging; audit comparison and tests.
python3 -B "$g/prepare.py" "$c" "$t" "$B/src"
cmp "$B/src/schedule.tsv" "$D/schedule.tsv"
python3 -B "$D/stage.py" "$B/src" "$B/variants"
python3 -B "$D/test_harness.py"
python3 -B "$D/reconcile.py" "$g/results/fresh-screen-20261225.tar.gz" "$t" "$B/replay"
for f in summary.json stages.tsv assessment-box-witnesses.jsonl; do cmp "$D/results/$f" "$B/replay/$f"; done
python3 -B "$D/test_audit.py" "$t"

# The 8 executables are built against G/current main headers using strict FP.
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -I"$G/genetik")
g++ "${flags[@]}" "$D/contracts.cpp" -o "$B/contracts"
"$B/contracts"
for u in gradient fresh_pair_screen domain_batch; do g++ "${flags[@]}" "$B/src/$u.cpp" -o "$B/$u"; done
for u in guard tree product random; do g++ "${flags[@]}" "$B/variants/$u.cpp" -o "$B/$u"; done
mkdir "$B/archive"
tar -xzf "$g/results/fresh-screen-20261225.tar.gz" -C "$B/archive"
root="$B/archive/fresh-screen-20261225"
python3 -B "$D/run_five_arms.py" --binaries "$B" --archive "$root" --schedule "$D/schedule.tsv" --out "$B/results"
python3 -B "$D/score_outputs.py" --result "$B/results" --archive "$root" --gradient "$B/gradient" --domain "$B/domain_batch" --witness "$t/witness.py" --out "$B/scoring"
python3 -B "$D/analyze_five_arms.py" --result "$B/results" --scored "$B/scoring" --archive "$root" --diagnose "$D/reference_diagnose.py" --out "$B/analysis"
```

The `results/raw/five-arm-replay.tar.gz` archive contains sanitized child outputs and the process accounting ledger. `results/analysis/per-run.tsv` and `summary.json` contain downstream results; `results/scoring/` preserves manifests, inputs, native scores, boundary checks, witnesses and scoring-child accounting. No output should be overwritten; use fresh output directories. The frozen raw archive records the actual run.

## Hashes

`results/preflight/manifest.json` records the Jetson compiler/flags, pinned input revisions, staged source digests and binary digests. The original trace archive SHA-256 is `9e6d2c0952c618757c16fc790f7ffe05ec741914381fa13f8b32734b34c82933`. The run schedule SHA-256 is `e440e53beea8e0c329f0e207d87eb3131bf1a4d5dc0415c378eb15e2ac1255d1`.
