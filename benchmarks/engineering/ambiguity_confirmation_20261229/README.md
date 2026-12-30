# Reproduce the coefficient ambiguity confirmation

[Results](REPORT.md) · [Frozen plan](PLAN.md) · [ARM64 replay task](JETSON_TASK.md)

The branch contains all fixed inputs and responses, source, full training logs,
predictions summarized by split, interval witnesses and checksums. There is no
dependency on a private archive. Use a clean, separate checkout at the evidence
commit, with GNU/Linux, Bash, GCC supporting C++20, Python 3.12, mpmath and SymPy.
The original versions were GCC 14.2, Python 3.12.16, mpmath 1.3.0 and SymPy 1.14.0.
These commands use a single shell from the repository root. No installation or
privileged operations are required.

## Verify the source and build

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset CONFIRM_DATA
d=benchmarks/engineering/ambiguity_confirmation_20261229
b="$PWD/build/benchmarks/confirmation"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
printf 'Working folder %s\n' "$w"
test "$(git rev-parse HEAD^)" = faa013e9d377ee21af5d621d6a0c595193aa7021
test "$(git rev-parse HEAD^^)" = 7f9e845780d1c9442822dccf1d1a2b0dedd38aab
mapfile -t frozen < <(git ls-tree -r --name-only HEAD^ -- "$d")
test "${#frozen[@]}" = 23
git diff --exit-code HEAD^ HEAD -- "${frozen[@]}"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
uname -m
"${CXX:-g++}" --version
python3 -B -c 'import mpmath, sympy, platform; print(platform.python_version(), mpmath.__version__, sympy.__version__)'
bash "$d/build.sh" release
"$b/screen" contracts
python3 -B "$d/test_polish.py" "$b/native"
(cd "$d" && python3 -B -m unittest -q test_guard test_polish test_confirmation)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -q test_witness)
```

## Recheck the archive without fitting the panel

```bash
TIMEFORMAT='elapsed %3R user %3U system %3S'
{ time (ulimit -t 360; timeout -k 3 540 bash "$d/audit.sh" "$d/evidence" "$w/replay"); } 2>&1 | tee "$w/replay.log"
python3 -B "$d/portability.py" "$d/evidence" "$w/replay" > "$w/replay_fields.json"
python3 -B "$d/report_tables.py" "$d/evidence" "$w/replay" > "$w/replay_tables.json"
python3 -B "$d/compare.py" "$d/evidence" "$w/replay" > "$w/replay_check.json"
cmp "$d/evidence/tables.json" "$w/replay_tables.json"
cat "$w/replay_check.json"
```

`data/inputs.json` binds the shuffled IDs and training-row hashes. Each `.f64` file
contains little-endian binary64 labels in that order. `dataset.py` regenerates the
coordinates. The scorer verifies each split hash from `data/keys.json`, then checks
the model with the native evaluator. Do not regenerate the scheduled files.

`read_closed` verifies the source binding, library, ordered training-log hash,
start layouts, work and choices. `verify_scan.py` enumerates the neighborhoods
again from stored centers, without repeating QR or fitting. `guard_audit.py` checks
the collisions and both decisions. `compare.py` ignores measured CPU and tests
agreement of the policy traces, score records, witnesses and aggregates. The
additional `portability.py` report separates native work, intermediate values and
expressions. Retain all differences, including failures caused by math-library drift.

## Optional sanitizer smoke on a disposable fixture

This uses disposable IDs only. Run before the scheduled pass. The original smoke
disabled leak detection. The address-space limits of the scheduled pass do not apply
to the instrumented build.

```bash
bash "$d/build.sh" sanitize
(
  export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1
  export UBSAN_OPTIONS=halt_on_error=1
  timeout 120 "$b/asan_screen" contracts
  python3 -B "$d/test_polish.py" "$b/asan"
  python3 -B "$d/generate.py" rehearsal "$w/fixture"
  (cd "$d" && CONFIRM_DATA="$w/fixture" python3 -B - <<'PY'
import sys
from dataset import inputs, rows, text
item=inputs()[0]
sys.stdout.buffer.write(text(rows(0, item["case"], "train", item["sha"])))
PY
  ) > "$w/rows"
  for arm in B N
  do
    timeout 120 "$b/asan_screen" "$arm" 0 < "$w/rows" > "$w/asan-$arm.tsv"
  done
)
```

## Live portability pass only

Only run this section for a separately requested host replay. Each ID is fitted
once on that host. Never retry a failed or partial fit. The single training
command checks combined CPU for itself and waited children and sets per-child
CPU, wall and address-space limits. `ulimit` adds per-process protection. Shell
timing records aggregate user and system CPU for each stage. The audit has a
separate 360 CPU / 540 elapsed second allowance. Include all child processes in
the resource report. Builds, tests and offline verification are separate.

```bash
test ! -e "$w/live"
test ! -e "$w/scored"
{ time (ulimit -t 600; timeout -k 3 900 python3 -B "$d/train.py" "$b/screen" "$w/live"); } 2>&1 | tee "$w/train.log"
{ time (ulimit -t 360; timeout -k 3 540 bash "$d/audit.sh" "$w/live" "$w/scored"); } 2>&1 | tee "$w/audit.log"
python3 -B "$d/portability.py" "$w/live" "$w/scored" > "$w/portability.json"
python3 -B "$d/report_tables.py" "$w/live" "$w/scored" > "$w/tables.json"
cat "$w/portability.json"
python3 -B "$d/compare.py" "$w/live" "$w/scored" > "$w/comparison.json"
cat "$w/comparison.json"
```

The strict comparison exits nonzero on any recorded difference and may stop
early on changed alignment or an incumbent change. Preserve the logs and compare
the records by ID. Report any difference in selected expressions, admissions,
proofs, scores or witnesses explicitly. The harness shares the incumbent, polish
and guard trace across policies. Do not count the four views as four full executions.

## Files

- `evidence/meta.json`, `library.tsv` and `proposals.jsonl.gz` hold the training
  closure, basis and raw calls. `evidence/cases.csv` gives the compact decisions.
- `scores.jsonl.gz` contains selected expressions, numerical scores, counterexample
  references, collisions and negative controls. `witnesses.jsonl.gz` holds interval
  evidence. Pairwise collision witnesses are in the score file.
- `summary.json` contains the two primary tests and gates. `scan.json` and
  `guard_scan.json` carry the independent enumeration counts. `detail.json` and
  `tables.json` give diagnostics. The CSV and aggregate tables are derived outputs.
- `SHA256SUMS` covers every file in this directory except itself.
