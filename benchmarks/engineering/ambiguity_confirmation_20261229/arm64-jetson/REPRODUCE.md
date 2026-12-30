# Reproduce the ARM64 qualification

This evidence is bound to source commit
`46551de34d3826f9142d9febd0e41a01f8c483fa`. It contains no production change.
Run the commands from a separate worktree at that commit; keep generated output
outside the checkout. The fixed 256-case live training pass is an exactly-once
step and must not be used as a retry procedure.

## Verify and run contracts

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset CONFIRM_DATA
D=benchmarks/engineering/ambiguity_confirmation_20261229
OUT=$(mktemp -d "${TMPDIR:-/tmp}/ambiguity-confirmation-arm64.XXXXXXXX")
B="$PWD/build/benchmarks/confirmation"
test "$(git rev-parse HEAD)" = 46551de34d3826f9142d9febd0e41a01f8c483fa
test "$(git rev-parse HEAD^)" = faa013e9d377ee21af5d621d6a0c595193aa7021
test "$(git rev-parse HEAD^^)" = 7f9e845780d1c9442822dccf1d1a2b0dedd38aab
(cd "$D" && sha256sum --strict -c SHA256SUMS)
bash "$D/build.sh" release
"$B/screen" contracts
python3 -B "$D/test_polish.py" "$B/native"
(cd "$D" && python3 -B -m unittest -q test_guard test_polish test_confirmation)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness &&
  python3 -B -m unittest -q test_witness)
```

The recorded environment was aarch64, GCC 13.3.0, Python 3.12.3, mpmath
1.2.1 and SymPy 1.12. The C++ build uses the frozen strict-FP release flags.

## Replay the retained x86-64 archive

This verification reads the frozen compressed archive and reruns the saved
postprocessing/audits; it performs no fit and does not regenerate the panel.

```bash
TIMEFORMAT='elapsed %3R user %3U system %3S'
{ time (ulimit -t 360; timeout -k 3 540 bash "$D/audit.sh" "$D/evidence" "$OUT/replay"); } 2>&1 | tee "$OUT/replay.log"
python3 -B "$D/portability.py" "$D/evidence" "$OUT/replay" > "$OUT/replay-fields.json"
python3 -B "$D/report_tables.py" "$D/evidence" "$OUT/replay" > "$OUT/replay-tables.json"
python3 -B "$D/compare.py" "$D/evidence" "$OUT/replay" > "$OUT/replay-comparison.json"
cmp "$D/evidence/tables.json" "$OUT/replay-tables.json"
cat "$OUT/replay-comparison.json"
```

## Disposable sanitizer smoke

As in the frozen README, the only generated inputs are the eight rehearsal IDs.
Use ASan leak detection off and do not use the rehearsal fixture in the panel.

```bash
bash "$D/build.sh" sanitize
(
  export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1
  export UBSAN_OPTIONS=halt_on_error=1
  timeout 120 "$B/asan_screen" contracts
  python3 -B "$D/test_polish.py" "$B/asan"
  python3 -B "$D/generate.py" rehearsal "$OUT/fixture"
  (cd "$D" && CONFIRM_DATA="$OUT/fixture" python3 -B - <<'PY' > "$OUT/rows"
import sys
from dataset import inputs, rows, text
item = inputs()[0]
sys.stdout.buffer.write(text(rows(0, item["case"], "train", item["sha"])))
PY
  )
  for arm in B N; do
    timeout 120 "$B/asan_screen" "$arm" 0 < "$OUT/rows" > "$OUT/asan-$arm.tsv"
  done
)
```

## One-shot live panel replay

Do this only when authorized for a fresh host portability replay. The command
closes all training decisions before `audit.sh` opens assessment information.
Do not invoke `generate.py schedule`, repeat a failed ID, or rerun training on
the same scheduled panel.

```bash
test ! -e "$OUT/live"
test ! -e "$OUT/scored"
TIMEFORMAT='elapsed %3R user %3U system %3S'
{ time (ulimit -t 600; timeout -k 3 900 python3 -B "$D/train.py" "$B/screen" "$OUT/live"); } 2>&1 | tee "$OUT/train.log"
{ time (ulimit -t 360; timeout -k 3 540 bash "$D/audit.sh" "$OUT/live" "$OUT/scored"); } 2>&1 | tee "$OUT/audit.log"
python3 -B "$D/portability.py" "$D/evidence" "$OUT/live" > "$OUT/portability.json"
python3 -B "$D/report_tables.py" "$OUT/live" "$OUT/scored" > "$OUT/tables.json"
python3 -B "$D/compare.py" "$D/evidence" "$OUT/scored" > "$OUT/comparison.json"
```

The authorized pass used 277.557 process-tree CPU / 278.027 elapsed seconds
for training and 32.765 CPU / 32.787 elapsed seconds for the scorer and audits.
The independent archive replay used 33.065 CPU / 33.105 elapsed seconds in
`audit.sh`. Detailed per-case records and all observed discrepancies are
preserved under [`evidence/`](evidence/).

## Evidence checksums

From this directory, verify sanitized result files with:

```bash
sha256sum --strict -c SHA256SUMS
```
