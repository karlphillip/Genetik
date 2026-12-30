# Native G replay

[Report](REPORT.md) · [Scope](PLAN.md) · [ARM64 instructions](JETSON_TASK.md)

Use one Bash session at the root of a clean checkout of this investigation
commit. Requires a C++20 compiler, Linux, Git, GNU timeout and SHA utilities,
Python 3.12 with mpmath and SymPy. Neither reference panel is regenerated.
The fixtures helper extracts only the two pinned subdirectories. No source
branch switch, production build or administrator privileges are needed.

## Pinned fixtures and Release tests

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset CONFIRM_DATA
d=benchmarks/engineering/native_coefficient_guard_20261230
b="$PWD/build/benchmarks/native"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
printf 'Working folder %s\n' "$w"
test "$(git rev-parse HEAD^)" = 7f9e845780d1c9442822dccf1d1a2b0dedd38aab
(cd "$d" && sha256sum --strict -c SHA256SUMS)
git fetch origin investigation/coefficient-ambiguity-20261229 investigation/ambiguity-confirmation-20261229
bash "$d/fixtures.sh" "$w/fixtures"
export PYTHONPATH="$PWD/benchmarks/engineering/equation_discovery_20261221/equation_witness"
uname -m
"${CXX:-g++}" --version
python3 -B -c 'import sys,mpmath,sympy;print(sys.version,mpmath.__version__,sympy.__version__)'
bash "$d/build.sh" release
timeout 90 "$b/tests"
python3 -B "$d/test_panel.py"
(cd "$w/fixtures/audit" && python3 -B -m unittest -q test_guard test_polish test_audit)
(cd "$w/fixtures/confirmation" && python3 -B -m unittest -q test_guard test_polish test_confirmation)
(cd "$PYTHONPATH" && python3 -B -m unittest -q test_witness)
```

The input commits are `75a1887baa50634879120dc8383cfa5177c00b47` and
`46551de34d3826f9142d9febd0e41a01f8c483fa`. On a disconnected checkout with
both objects present, omit only the fetch. The Python harness checks their
manifest digests and each listed file. Retain the output from each stage.

## Offline archive verification

This uses the original Genetik scorer on the returned expressions and checks
the independent and tied search records against the pinned source traces.
It runs neither the upstream fitter nor the coefficient postprocessor.

```bash
bash "$d/verify.sh" "$w/fixtures" "$d/evidence" "$w/offline"
for panel in audit confirmation; do
    cmp "$d/evidence/$panel/summary.json" "$w/offline/$panel/summary.json"
done
```

## Run the postprocessors on the existing incumbents

Run once per host for a live replay. The driver accepts only the incumbent
and 128 training rows. Both modes use a single worker process per panel.
The CPU, elapsed and address-space limits are applied by `panel.py`. The
serialized outputs in `out.jsonl.gz` follow the source row order with refusals
omitted. Each meta record binds the input bytes, worker file and raw log by
SHA-256. Output directories are exclusively created. Never rerun upstream
fitting or replace an unsuccessful record.

```bash
for panel in audit confirmation; do
    for mode in native reference; do
        python3 -B "$d/panel.py" "$panel" "$w/fixtures/$panel" "$b/driver" "$w/live" "$mode"
    done
done
bash "$d/verify.sh" "$w/fixtures" "$w/live" "$w/scored"
```

Each cases CSV must match the published one including refusals. Compare totals,
counters, veto IDs, changed outputs and proof losses by ID. Summary CPU values
are host-specific. For any difference retain the first mismatching row and
the diagnostic information from `summary.json`. The strict comparison exits
nonzero on discrepancies. A replay of stored evidence can use the offline
commands again with a fresh destination.

## Sanitizer pass

The instrumented comparison takes its training inputs from the two fixed
archives and compares every non-timing trace field. The sanitizer run uses a
separate build without the Release address-space restriction. The original
host needed leak detection disabled.

```bash
bash "$d/build.sh" sanitize
(
    export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1
    export UBSAN_OPTIONS=halt_on_error=1
    timeout 90 "$b/tests_asan"
    for panel in audit confirmation; do
        python3 -B "$d/instrumented.py" "$panel" "$w/fixtures/$panel" "$b/driver_asan" "$w/live"
    done
)
```

For an offline instrumented check use `"$d/evidence"` instead of `"$w/live"`.

## Reading the evidence

- `evidence/{audit,confirmation}/cases.csv` includes each ID, selected G tree,
  four MSE and prediction-bit agreement counts, and O/U/G outcomes.
- The adjacent `summary.json` gives the comparison and process CPU.
  `native/` and `reference/` hold raw traces and worker receipts.
- `Precision.hpp` and `Guard.hpp` implement the prototype.
  The representation uses Genetik's expression nodes. The experimental
  result borrows the incumbent or its own proposal through `selected()`.
  Both owners must outlive the borrowed reference. Do not apply a diagnostic
  proposal directly. No public header or package is installed.
- U proposals use the original independent and tied high-precision searches
  in the Python timing reference. `reference.py` reimplements only the G
  single-step checks to avoid charging for H. The original U/G decisions
  and G counters are also verified separately for both workers.
