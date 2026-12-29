# Reproduce the coefficient ambiguity audit

[Plan](PLAN.md) · [Results](REPORT.md) · [Jetson assignment](JETSON_TASK.md)

The branch includes the code, frozen response columns, incumbent expressions,
bindings, raw training and scoring records, and witnesses. Python 3.12.16,
mpmath 1.3.0, SymPy 1.14.0, GCC 14.2.0 and Linux x86-64 were used here.
Use a POSIX host with GNU timeout, SHA utilities and a C++20 compiler.
Run from the root of a fresh checkout of the exact evidence commit.

## Check the archive and run focused tests

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=benchmarks/engineering/coefficient_ambiguity_20261229
b="$PWD/build/benchmarks/ambiguity"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
echo "$w"
test "$(git rev-parse HEAD^)" = 8d327bbfd6601febd52b7320d1dd3cbab47577b9
test "$(git rev-parse HEAD^^)" = 7f9e845780d1c9442822dccf1d1a2b0dedd38aab
git diff --exit-code HEAD^ HEAD -- "$d/data" "$d/PLAN.md" "$d/regressions.json" \
    "$d/train.py" "$d/dataset.py" "$d/polish.py" "$d/guard.py" "$d/algebra.py" \
    "$d/build.sh" "$d/native.cpp" "$d/extract.py" "$d/test_guard.py" "$d/test_polish.py"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
g++ --version
python3 -B -c 'import sys,mpmath,sympy; print(sys.version,mpmath.__version__,sympy.__version__)'
time bash "$d/build.sh" release
(cd "$d" && python3 -B -m unittest -v test_polish test_guard test_audit)
(cd "$d/../equation_discovery_20261221/equation_witness" && python3 -B -m unittest -v test_witness)
timeout 30 python3 -B "$d/test_polish.py" "$b/native"
time bash "$d/build.sh" sanitize
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 timeout 60 python3 -B "$d/test_polish.py" "$b/asan"
```

The native smoke uses a disposable expression. The three prior examples
in `regressions.json` exercise guard logic on saved expressions only.
They are outside both new panels. To reproduce the extraction if the
three original worktrees are available, define `ninth`, `transfer` and
`prior` as the checkout roots of the three commits in PLAN.md respectively.

```bash
python3 -B "$d/extract.py" \
    "$ninth/benchmarks/engineering/full_ninth_20261229" \
    "$transfer/benchmarks/engineering/structural_confirmation_20261229" \
    "$prior/benchmarks/engineering/coefficient_identifiability_20261229" "$w/extracted"
diff -rq "$d/data" "$w/extracted"
```

The extraction cross-checks the final raw training field against the
archived score binding and excludes overlapping IDs and training hashes.
It extracts previously stored little-endian binary64 label blocks. All
coordinates are reconstructed from the existing schedule and checked
against the original split hashes. No new data are sampled.

## Replay the archive without fitting

```bash
TIMEFORMAT='elapsed %3R user %3U system %3S'
time (ulimit -t 360; timeout -k 3 540 bash "$d/audit.sh" "$d/evidence" "$w/replay")
python3 -B "$d/compare.py" "$d/evidence" "$w/replay" > "$w/offline.json"
cat "$w/offline.json"
```

`score.py` checks completion, source hashes and the hash of the
uncompressed training log. It replays proposal choices before opening
the offline score keys and assessment rows. It requires the archived
incumbent scores to match. Genetik parses and evaluates each selected
expression and alternative, counting signs of zero in bit comparisons.
`verify_scan.py` checks every U center neighborhood via binary encodings.
`guard_audit.py` separately reconstructs the guards from the U expression,
with the opposite traversal order and independent bit comparisons.
`detail.py` counts vetoes, changes and CPU from the saved evidence.

## Single live ARM64 replay

Only after offline verification in the same shell, run once on ARM64.
Use a new empty run location under `w`. Do not retry failed fits.

```bash
time (ulimit -t 600; timeout -k 3 900 python3 -B "$d/train.py" "$w/training")
cat "$w/training/meta.json"
time (ulimit -t 360; timeout -k 3 540 bash "$d/audit.sh" "$w/training" "$w/scored")
python3 -B "$d/compare.py" "$w/training" "$w/scored" > "$w/comparison.json"
cat "$w/comparison.json"
```

The trainer sums parent process CPU and reaped child CPU with a stop
margin before each call. There is one worker at a time, independently
limited to 512 MiB of address space, eight CPU seconds and a 15-second
subprocess timeout. Shell CPU limits alone apply per process. Track
aggregate CPU and elapsed time for the offline assessment as well.
Record tests, verification, builds and packaging separately.

A nonzero comparison exit preserves differences for inspection. Separate
selection, trace, score, proof and bit changes. Only timing, host metadata
and gzip representation are excluded from the logical comparison.
Do not adjust tolerances or rewrite a failed record.

## Evidence layout

- `data/inputs.json` provides only case IDs, training digests and incumbents.
  `data/keys.json` holds the separate assessment mapping. `data/origin.json`
  lists hashes for the source archive files.
- `evidence/meta.json` binds the uncompressed `proposals.jsonl.gz` stream.
  Each entry has source binding and, where a model exists, all proposal
  centers, matches, guard collisions, decisions and process CPU.
- `scores.jsonl.gz` holds predictions summarized by split, counterexamples
  between colliding models, and links to the generating-law checks in
  `witnesses.jsonl.gz`. `cases.csv` retains each refusal for every policy.
- `summary.json` gives the criteria, paired counts, veto outcomes and
  discrepancies. `detail.json` describes changes from the original expressions.
  `scan.json` and `guard_scan.json` are the independent work replays.
