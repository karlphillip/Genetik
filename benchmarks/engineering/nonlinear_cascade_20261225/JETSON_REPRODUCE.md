# Reproduce and verify the Jetson nonlinear cascade investigation

## Verify frozen source, reference evidence and results

Use a current Genetik checkout and fetch the exact branches:

```bash
git fetch origin investigation/nonlinear-cascade-20261225 investigation/nonlinear-dictionary-results-20261225
test "$(git rev-parse origin/investigation/nonlinear-cascade-20261225)" = 7cc06306108589379749c90c0ca0abad6c337989
test "$(git rev-parse origin/investigation/nonlinear-dictionary-results-20261225)" = 3295a0f806417f914e044a8e30c0c11522f98c10
```

In the published result branch, verify the frozen implementation and archived input evidence:

```bash
repo="$PWD"
d="$repo/benchmarks/engineering/nonlinear_cascade_20261225/implementation"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
archive="$ARCHIVE_ROOT/benchmarks/engineering/nonlinear_dictionary_20261225/results/jetson-20261225/panel"
(cd "$archive" && sha256sum --strict -c "$d/ARCHIVE.sha256")
(cd "$repo" && sha256sum --strict -c benchmarks/engineering/nonlinear_cascade_20261225/JETSON_SHA256SUMS)
```

`JETSON_SHA256SUMS` includes the frozen source snapshot and retained outputs. The original source SHA manifest intentionally remains unmodified. Set `ARCHIVE_ROOT` to a separate worktree at the pinned reference commit before checking the referenced input archive:

```bash
archive="$ARCHIVE_ROOT/benchmarks/engineering/nonlinear_dictionary_20261225/results/jetson-20261225/panel"
(cd "$archive" && sha256sum --strict -c "$PWD/benchmarks/engineering/nonlinear_cascade_20261225/implementation/ARCHIVE.sha256")
```

## Rebuild and replay the archive

Requirements: Linux ARM64, GCC 13 or later, Python 3.12, and strict floating-point compilation. `OUT` must be a new absolute scratch directory.

```bash
set -euo pipefail
repo="$PWD"
d="$repo/benchmarks/engineering/nonlinear_cascade_20261225/implementation"
a="$ARCHIVE_ROOT/benchmarks/engineering/nonlinear_dictionary_20261225/results/jetson-20261225/panel"
mkdir -p "$OUT"
bash "$d/build.sh" "$repo" "$OUT/bin"
python3 -B "$d/check.py" "$OUT/bin"
python3 -B "$d/replay.py" fit "$a" "$OUT/bin" "$OUT/replay"
python3 -B "$d/replay.py" score "$a" "$OUT/bin" "$OUT/replay"
python3 -B "$d/panel.py" fit archive "$OUT/bin" "$OUT/replay/standalone" "$a"
python3 -B "$d/panel.py" score archive "$OUT/bin" "$OUT/replay/standalone" "$a"
python3 -B "$d/analysis.py" "$a" "$OUT/bin" "$OUT/replay" > "$OUT/replay/audit.json"
diff -u "$d/results/routes.tsv" "$OUT/replay/routes.tsv"
```

`ARCHIVE_ROOT` must be checked out at `3295a0f806417f914e044a8e30c0c11522f98c10`. The retained replay output already contains the Jetson results and does not require rerunning the archived evolutionary calls.

## Verify the fresh output without rerunning searches

```bash
repo="$PWD"
cd "$repo/benchmarks/engineering/nonlinear_cascade_20261225/implementation"
python3 -B - <<'PY'
import csv
from pathlib import Path
from panel import fresh, require
with Path('schedule.tsv').open() as f:
    rows = list(csv.reader(f, delimiter='\t'))
require([tuple(r) for r in rows[1:]] == list(fresh()), 'schedule mismatch')
require(len(rows) - 1 == 162 and sum(len(r[2]) for r in rows[1:]) == 648,
        'dataset/call count mismatch')
print('162 scheduled IDs and 648 calls verified')
PY
python3 -B summarize.py "$repo/benchmarks/engineering/nonlinear_cascade_20261225/results/jetson-20261225/fresh" > /tmp/nonlinear-cascade-summary.json
cmp /tmp/nonlinear-cascade-summary.json "$repo/benchmarks/engineering/nonlinear_cascade_20261225/results/jetson-20261225/fresh/summary.json"
```

The `summarize.py` command above is also available as:

```bash
python3 -B benchmarks/engineering/nonlinear_cascade_20261225/implementation/summarize.py \
  benchmarks/engineering/nonlinear_cascade_20261225/results/jetson-20261225/fresh
```

## Optional full fresh rerun

A complete fresh rerun consumes all 648 scheduled calls. Do not use the already-populated result path. This investigation’s approval allowed the original panel exactly once; a repeat needs separate authorization. If separately authorized, build the binaries and use a new `OUT`:

```bash
D="$PWD/benchmarks/engineering/nonlinear_cascade_20261225/implementation"
{ time -p python3 -B "$D/panel.py" fit fresh "$OUT/bin" "$OUT/fresh"; } 2> "$OUT/fresh-time.txt"
python3 -B "$D/panel.py" score fresh "$OUT/bin" "$OUT/fresh"
python3 -B "$D/summarize.py" "$OUT/fresh" > "$OUT/fresh/summary.json"
```

Each policy child has an enforced six-CPU-second limit; the runner enforces the 2,400 CPU / 3,300 elapsed second investigation caps. The new panel’s training decisions are made before assessment scoring. Do not regenerate or replace scheduled IDs to improve a result.
