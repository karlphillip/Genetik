# Reproduction

The full source and schedule are preserved under `frozen/`. Rebuild on the pinned production base with GCC and Python 3, then use the copied stage sources. The panel in `results/` has already been consumed once; do not rerun or retry it.

```bash
set -euo pipefail
unset PYTHONOPTIMIZE
export LC_ALL=C
pkg=benchmarks/engineering/intercept_retry_confirmation_arm64_20261230
stage="$pkg/frozen/stage"
mkdir -p build/benchmarks
build=$(mktemp -d "$PWD/build/benchmarks/intercept-confirmation.XXXXXXXX")/release
bash "$pkg/build_frozen.sh" "$build"
python3 -B "$stage/tests.py"
python3 -B "$stage/verify_binary64.py" "$build/worker"
```

The published run can be checked without fitting:

```bash
pkg=benchmarks/engineering/intercept_retry_confirmation_arm64_20261230
(cd "$pkg/frozen/stage" && sha256sum --strict -c ../../evidence/preflight/stage-copy.sha256)
(cd "$pkg/results" && sha256sum --strict -c SHA256SUMS)
python3 -B "$pkg/analyze_strata.py" "$pkg/results/cases.csv" \
  "$pkg/results/training.jsonl" /tmp/intercept-strata.json
cmp "$pkg/results/strata.json" /tmp/intercept-strata.json
```

`build_frozen.sh` archives only the production headers at the pinned base, then compiles the already-frozen instrumented C++ source and selector. It does not retrieve or modify a production or research branch.

If conducting a future experiment, make a new preregistered schedule and output directory. Never rerun this consumed schedule. For this panel, the frozen one-pass command and resource settings are in [PLAN.md](PLAN.md), and the actual invocation order is in [EXECUTION.md](EXECUTION.md).
