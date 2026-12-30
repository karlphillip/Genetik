# Reproduction

Run from a Git worktree with the pinned handoff commit and the production base objects available. The final package includes all prepared Python/C++ sources, fixture code, controls, schedule, exclusions and prior training hashes under `frozen/`.

```bash
set -euo pipefail
unset PYTHONOPTIMIZE
export LC_ALL=C
pkg=benchmarks/engineering/intercept_retry_confirmation_arm64_20261230
stage="$pkg/frozen/stage"
python3 -B "$pkg/frozen/stage/tests.py"
python3 -B "$pkg/frozen/stage/verify_binary64.py" build/worker
```

To rebuild the exact worker and selector, create a fresh ignored directory under `build/benchmarks/`, run `bash "$stage/build.sh" "$build"`, and verify source/build hashes against `evidence/preflight/build.sha256`. The stage's build script archives production headers from the pinned base and takes the worker source/fixtures from the pinned Git object IDs.

The scheduled fit output is append-once. Never rerun it or retry a failed scheduled call. Run the exact frozen `run_training.py` command in `JETSON_TASK.md` once, then hash `training.jsonl`, invoke the pinned `postprocess.py` once, and invoke `decision.py` after review. Keep all work within the separate run and postprocess ceilings. This procedure is documented for reproducibility; it is not permission to rerun this consumed panel.
