# Reproducing the coefficient identifiability probe

See [PLAN.md](PLAN.md) for the frozen selection method,
[REPORT.md](REPORT.md) for conclusions and [JETSON_TASK.md](JETSON_TASK.md)
for the separate ARM64 task. All input data are synthetic. No external
dataset or installed Genetik package is needed.

The x86-64 run used Linux, GCC 14.2.0, Python 3.12.16, mpmath 1.3.0
and SymPy 1.14.0. Use a strict C++20 build. The scripts use POSIX
resource limits, GNU timeout and Bash. From a new checkout at the exact
investigation head, use one shell for the commands below.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=benchmarks/engineering/coefficient_identifiability_20261229
b="$PWD/build/benchmarks/coef"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
echo "$w"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
test "$(git rev-parse HEAD^)" = 8860e08f1db681cac7984025edef8573b4f1d22d
test "$(git rev-parse HEAD^^)" = 7f9e845780d1c9442822dccf1d1a2b0dedd38aab
git diff --exit-code HEAD^ HEAD -- "$d/data" "$d/PLAN.md" "$d/train.py" \
    "$d/dataset.py" "$d/polish.py" "$d/build.sh" "$d/native.cpp"
g++ --version
python3 -B -c 'import sys,mpmath,sympy; print(sys.version,mpmath.__version__,sympy.__version__)'
bash "$d/build.sh" release
(cd "$d" && python3 -B -m unittest -v test_polish test_audit)
(cd "$d/../equation_discovery_20261221/equation_witness" && python3 -B -m unittest -v test_witness)
python3 -B "$d/test_polish.py" "$b/native"
bash "$d/build.sh" sanitize
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 python3 -B "$d/test_polish.py" "$b/asan"
```

If the original x86-64 archive is already available in a checkout
at `b32cf3ec94bef77b3789f8ce1feb47e22462dcb8`, set `prior` to that
checkout's root. The following optional check reproduced the committed
inputs byte for byte.

```bash
python3 -B "$d/extract.py" "$prior/benchmarks/engineering/full_ninth_20261229" "$w/inputs"
diff -rq "$d/data" "$w/inputs"
```

## Recheck the archive without fitting

```bash
time timeout -k 3 120 python3 -B "$d/verify_scan.py" "$d/evidence" > "$w/scan.json"
cmp "$d/evidence/scan.json" "$w/scan.json"
time timeout -k 3 180 python3 -B "$d/score.py" "$b/native" "$d/evidence" "$w/replay"
time timeout -k 3 60 python3 -B "$d/sensitivity.py" "$b/native" "$d/evidence" "$w/replay" > "$w/replay/sensitivity.json"
python3 -B "$d/compare.py" "$d/evidence" "$w/replay" > "$w/offline.json"
cat "$w/offline.json"
```

The replay regenerates coordinates and verifies the four split hashes.
The recorded response columns are little-endian binary64 values, one
block per ID in the order of `inputs.json`. The native evaluator checks
expression round trips, finite predictions, sign-aware exact-match
counts and strict FP errors on 128 training, 256 interpolation, 256
outside and 27 boundary points per returned expression. The score
audit checks the archived N metrics exactly. A mismatch is a result
to retain and investigate. Do not silently relax the comparison.

`verify_scan.py` independently reconstructs positive floating-point
neighbors by incrementing their binary encodings. It reuses the saved
centers and tree layout enumeration, with separate evaluation and bit
comparisons. It does not repeat Gauss-Newton. `compare.py` ignores times,
RSS, gzip metadata and architecture labels. It reports selection, trace,
assessment, proof, strict, MSE and prediction-bit differences separately.
A changed diagnostic can therefore produce an overall nonzero exit even
when policy decisions agree.

## One live replay on a separate architecture only

The x86-64 schedule has already run. For the ARM64 qualification, use
the existing inputs in the published order once, after the above checks.
Leave failed folders untouched. No training retry.

```bash
time (ulimit -t 400; timeout -k 3 600 python3 -B "$d/train.py" "$w/training")
cat "$w/training/meta.json"
time (ulimit -t 240; timeout -k 3 360 python3 -B "$d/score.py" "$b/native" "$w/training" "$w/scored")
time timeout -k 3 60 python3 -B "$d/sensitivity.py" "$b/native" "$w/training" "$w/scored" > "$w/scored/sensitivity.json"
time timeout -k 3 120 python3 -B "$d/verify_scan.py" "$w/training" > "$w/scored/scan.json"
cmp "$d/evidence/scan.json" "$w/scored/scan.json"
python3 -B "$d/compare.py" "$w/training" "$w/scored" > "$w/comparison.json"
cat "$w/comparison.json"
```

The trainer sums parent process CPU and reaped child CPU at each
dispatch, with a conservative stop margin. Each child has its own CPU,
address-space and wall limit. A shell CPU limit alone is per process.
Also measure the entire offline assessment process tree, including
children, against 240 CPU and 360 elapsed seconds. Account separately
for disposable checks, independent verification, build and packaging.
The offline scorer and sensitivity check have no fitting path.

## Files

- `data/inputs.json` contains only IDs, training digests and incumbents.
  A dot denotes refusal. `data/audit_keys.json` is for offline use only.
- `evidence/meta.json` binds the uncompressed proposal stream and
  training source. `proposals.jsonl.gz` contains centers, matches,
  counters and all five policy decisions including the implicit N.
- `scores.jsonl.gz` has each returned model and its metrics.
  `cases.csv` retains the complete schedule including refusals.
  `witnesses.jsonl.gz` contains interval bounds and points.
- `controls.jsonl.gz` contains oracle checks. Each `diff` pair counts
  disagreements with the locally evaluated truth tree and the frozen
  labels respectively. Coupled steps refer to magnitudes.
- `sensitivity.json` records the separate retrospective one-literal
  check. Only training bits determine which alternatives collide.
  Test outcomes and real identities describe the collisions afterward.
  `summary.json` contains the fixed decision. `scan.json` is the
  independent enumeration count.
