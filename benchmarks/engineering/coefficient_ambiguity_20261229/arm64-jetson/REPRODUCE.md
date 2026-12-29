# ARM64 reproduction

Run from the root of a fresh checkout of the exact source commit:

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=benchmarks/engineering/coefficient_ambiguity_20261229
b=build/benchmarks/ambiguity
w=$(mktemp -d "$PWD/build/benchmarks/ambiguity-arm64/run.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
test "$(git rev-parse HEAD)" = 75a1887baa50634879120dc8383cfa5177c00b47
test "$(git rev-parse HEAD^)" = 8d327bbfd6601febd52b7320d1dd3cbab47577b9
test "$(git rev-parse HEAD^^)" = 7f9e845780d1c9442822dccf1d1a2b0dedd38aab
bash "$d/build.sh" release
(cd "$d" && python3 -B -m unittest -v test_polish test_guard test_audit)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
timeout 30 python3 -B "$d/test_polish.py" "$b/native"
bash "$d/build.sh" sanitize
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 timeout 60 python3 -B "$d/test_polish.py" "$b/asan"

# First verify retained x86-64 output; this does not launch a search.
TIMEFORMAT='elapsed %3R user %3U system %3S'
time (ulimit -t 360; timeout -k 3 540 bash "$d/audit.sh" "$d/evidence" "$w/x86-replay")
python3 -B "$d/compare.py" "$d/evidence" "$w/x86-replay" > "$w/x86-comparison.json"

# The fixed ARM64 training pass: execute once, without assessment inputs.
time (ulimit -t 600; timeout -k 3 900 python3 -B "$d/train.py" "$w/training")
cat "$w/training/meta.json"

# Scoring begins only after the closed training log and its hash are verified.
time (ulimit -t 360; timeout -k 3 540 bash "$d/audit.sh" "$w/training" "$w/scored")
python3 -B "$d/compare.py" "$d/evidence" "$w/scored" > "$w/comparison.json"
cat "$w/comparison.json"
```

The released `train.py` creates one child per non-refused incumbent, passes
only that incumbent and 128 training rows, and sets worker resource limits.
It does not load `data/keys.json`. The production audit validates the closed
training log before the separate scorer opens assessment mappings. Do not
rerun the fixed live pass to replace a result.

The result bundle in `evidence/` contains the exact ARM64 training log,
closed metadata, scored rows, witnesses, independent scan outputs and the
machine comparison. Its `SHA256SUMS` records integrity of the published files.
