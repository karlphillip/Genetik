# ARM64 intercept-preservation experiment

This benchmark tests one post-refusal profiled-intercept LM retry while preserving the original N result. It is benchmark-only and does not change Genetik code or defaults.

The supplied handoff is `investigation/intercept-preservation-audit-20261230` at `4a6b3e3d1f994c133735a36064ae89c189d8ab79`. That directory contains its own README, task, derived files, worker patch, selector, smoke and schedule. The six other files named in the handoff request (`inputs.json`, `summary.json`, `refusals.csv`, `attribute.py`, and related README/task) actually belong to its pinned predecessor `investigation/guarded-upstream-attribution-20261230` at `51d63717bf90852e37ee81333d1177252eb7b746`; this branch preserves those files under `attribution_source/` with their original byte hashes. The published task’s first `build.sh` archive command extracted an empty tree when executed from its nested directory. This branch corrects that packaging path to archive `7f9e845…:genetik` from the repository root. No Genetik header or production source is changed.

The complete frozen protocol is in [PLAN.md](PLAN.md). The scheduled matrix has not been run at this protocol revision. All target, training, scoring and witness behavior is synthetic and documented there.

## Reproduction

Fetch the pinned dependencies directly from GitHub. From the repository root:

```bash
set -euo pipefail
for branch in \
  investigation/intercept-preservation-audit-20261230 \
  investigation/guarded-upstream-intercept-20261230 \
  investigation/guarded-upstream-attribution-20261230 \
  investigation/ambiguity-confirmation-20261229; do
  git fetch --no-tags origin "refs/heads/$branch"
done
git fetch --no-tags origin main
d=benchmarks/engineering/intercept_preservation_arm64_20261230
build=$(mktemp -d)/build
bash "$d/build.sh" "$build"
python3 -B "$d/tests.py"
python3 -B "$d/smoke.py" "$build"
python3 -B "$d/verify_binary64.py" "$build/worker"
python3 -B "$d/replay.py" "$build/selector_test" "$(mktemp -d)/replay"
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
  g++ -std=c++20 -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined \
      -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror \
      -I"$d" -I"$build/genetik" "$build/screen.cpp" -o /tmp/intercept-worker-asan
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
  /tmp/intercept-worker-asan contracts
```

Compare the replay output directory with `derived/`. Reproduce the pinned upstream attribution from `attribution_source/` and compare both outputs byte-for-byte. The frozen schedule checksum can be checked with `sha256sum -c` against PLAN.md. Generate the disposable schedule and run the complete production runner, scorer and aggregator on it before any scheduled run:

```bash
python3 -B "$d/disposable_schedule.py" "$build/fixtures.py" > /tmp/intercept-disposable.json
python3 -B "$d/run_training.py" "$build/worker" "$build/fixtures.py" /tmp/intercept-disposable.json /tmp/intercept-training.jsonl --disposable
python3 -B "$d/score.py" "$build/worker" "$build/fixtures.py" /tmp/intercept-disposable.json /tmp/intercept-training.jsonl /tmp/intercept-scores.jsonl --disposable
python3 -B "$d/analyze.py" /tmp/intercept-training.jsonl /tmp/intercept-scores.jsonl /tmp/intercept-report.json /tmp/intercept-cases.csv --disposable
```

For the frozen panel, use the committed `schedule.json`, omit `--disposable`, and use new output paths. The scheduled runner and scorer refuse existing output paths. Run only once:

```bash
python3 -B "$d/run_training.py" "$build/worker" "$build/fixtures.py" "$d/schedule.json" results/training.jsonl
python3 -B "$d/score.py" "$build/worker" "$build/fixtures.py" "$d/schedule.json" results/training.jsonl results/scores.jsonl
python3 -B "$d/analyze.py" results/training.jsonl results/scores.jsonl results/summary.json results/cases.csv
```

The task-listed schedule digest is checked by both production-path scripts. The runner sends only training rows to fitting children; scorer input is not created until training is complete. Any failed worker keeps its record and yields an incomplete panel. No fit retries.

`tests.py`, `smoke.py`, and `verify_binary64.py` exercise route, cap, prefix, binding, exact scorer-key, bitwise-equality, negative-control, and refusal behavior on disposable inputs. `attribution_source/attribute.py` is the published offline checker with its pinned source manifest and expected outputs. The original `derived/` is the archived retrospective replay and is never overwritten.

## Output files

- `results/training.jsonl`: one record per scheduled worker, raw stdout/stderr, per-child CPU/elapsed/RSS, attempts and prefix/route validation. No target string or held-out rows.
- `results/scores.jsonl`: independent MSE, binary64 prediction equality, restricted identity, interval disposition and exact split digests for N, S, U, and the diagnostic first-eight N winner.
- `results/cases.csv`: paired per-case results including family, grid/continuous class, work, CPU, MSE, identities, witness status and complexity.
- `results/summary.json`: total, family and coefficient-class outcomes, exact paired tests with Holm correction, stratified bootstrap, CPU ratios and acceptance assessment.
- `results/SHA256SUMS`: artifact checksums.

The interval witness checker only disproves real-function identity when two outward-rounded enclosures are separated at a point in the declared box. Its unresolved disposition is not proof. Bitwise equality compares the pinned C++ evaluator on the same split points and is not mathematical identity.
