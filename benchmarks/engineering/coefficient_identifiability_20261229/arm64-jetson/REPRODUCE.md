# Reproduction on ARM64

Start from the exact published input commit `dac069709bcfec1bcfd3f404f4c71b09a474f3d6`.
The archived reference is the same branch's `evidence/` directory. These
commands use the published panel only; they do not generate datasets or
repeat structural search. Run from repository root.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=benchmarks/engineering/coefficient_identifiability_20261229
b="$PWD/build/benchmarks/coef"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
test "$(git rev-parse HEAD^)" = 8860e08f1db681cac7984025edef8573b4f1d22d
test "$(git rev-parse HEAD^^)" = 7f9e845780d1c9442822dccf1d1a2b0dedd38aab
git diff --exit-code HEAD^ HEAD -- "$d/data" "$d/PLAN.md" "$d/train.py" \
    "$d/dataset.py" "$d/polish.py" "$d/build.sh" "$d/native.cpp"
g++ --version
python3 -B -c 'import sys,mpmath,sympy; print(sys.version,mpmath.__version__,sympy.__version__)'
bash "$d/build.sh" release
(cd "$d" && python3 -B -m unittest -v test_polish test_audit)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && \
    python3 -B -m unittest -v test_witness)
python3 -B "$d/test_polish.py" "$b/native"
bash "$d/build.sh" sanitize
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 python3 -B "$d/test_polish.py" "$b/asan"
```

Only after these checks, run the fixed training replay once:

```bash
time (ulimit -t 400; timeout -k 3 600 python3 -B "$d/train.py" "$w/training")
cat "$w/training/meta.json"
time timeout -k 3 240 python3 -B "$d/score.py" "$b/native" "$w/training" "$w/scored"
time timeout -k 3 60 python3 -B "$d/sensitivity.py" "$b/native" "$w/training" "$w/scored" > "$w/scored/sensitivity.json"
time timeout -k 3 120 python3 -B "$d/verify_scan.py" "$w/training" > "$w/scored/scan.json"
cmp "$d/evidence/scan.json" "$w/scored/scan.json"
python3 -B "$d/compare.py" "$w/training" "$w/scored" > "$w/comparison.json"
cat "$w/comparison.json"
```

The trainer enforces the 400 process-CPU / 600 elapsed aggregate limits,
checks its stop margin, and runs each worker with eight CPU seconds, a
15-second subprocess timeout and a 512 MiB address-space limit. The
scorer and later sensitivity audit run only after the training log closes.
The independent scan is a saved-center audit and performs no fitting.

`evidence/proposals.jsonl.gz` is the deterministic-gzip form of the closed
ARM64 training log; decompress it to compare the SHA in
`evidence/training-meta.json`. The remaining evidence files are the exact
scorer, control, witness, sensitivity, scan and comparison outputs.
`evidence/resource-by-case.csv` binds prior full-ninth N fitting attempt
counts to these same IDs and records ARM64 polish work. `SHA256SUMS` covers
all published result artifacts.

Bash's `time` is used because `/usr/bin/time` is not present on the
qualification image. The report records both toolchain differences and
resource measurements. Per-child elapsed times are not emitted by the
frozen trainer; its timeout was enforced and total elapsed was recorded.
