# Reproduce the development analysis

Use the reference checkout containing this directory, plus a separate checkout at the pinned Jetson evidence revision. Set ARCHIVE_ROOT to that checkout and OUT to a new absolute scratch path. Genetik headers come from the reference branch based on 28e9be6b5f930e6ea876e6fa4800df934cc769fb. Use Linux with GCC 13+ and Python 3.12. All commands below run from the reference repository root.

```bash
set -euo pipefail
d="$PWD/benchmarks/engineering/nonlinear_cascade_20261225"
a="$ARCHIVE_ROOT/benchmarks/engineering/nonlinear_dictionary_20261225/results/jetson-20261225/panel"
test "$(git -C "$ARCHIVE_ROOT" rev-parse HEAD)" = 3295a0f806417f914e044a8e30c0c11522f98c10
(cd "$a" && sha256sum --strict -c "$d/ARCHIVE.sha256")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
mkdir "$OUT"
bash "$d/build.sh" "$PWD" "$OUT/bin"
python3 -B "$d/check.py" "$OUT/bin"
python3 -B "$d/replay.py" fit "$a" "$OUT/bin" "$OUT/replay"
python3 -B "$d/replay.py" score "$a" "$OUT/bin" "$OUT/replay"
python3 -B "$d/panel.py" fit archive "$OUT/bin" "$OUT/replay/standalone" "$a"
python3 -B "$d/panel.py" score archive "$OUT/bin" "$OUT/replay/standalone" "$a"
python3 -B "$d/analysis.py" "$a" "$OUT/bin" "$OUT/replay" > "$OUT/replay/audit.json"
diff -u "$d/results/routes.tsv" "$OUT/replay/routes.tsv"
```

The two fit-only replays do not launch historical evolutionary runs. The separate disposable check executes all policies on two small fixtures. Compare the route table and per-ID numerical classifications before interpreting any platform difference. Timing and low-order literal differences must be reported separately. The audit requires unchanged training input hashes, scores and witnesses for the retained Jetson records. If score or binding checks disagree, retain both records and investigate without editing earlier results.

Each prospective H call records the public search and fitting details. Use process CPU from the outer runner for cost comparisons. The H internal clock reads time since process start and includes prior stages when invoked from C. The earlier-stage CPU must not be added again. Sampling an output at a single training-domain probe never certifies global validity.
