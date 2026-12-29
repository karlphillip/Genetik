#!/usr/bin/env bash
# Run from the repository root with a closed training folder and a new destination.
set -euo pipefail
d=benchmarks/engineering/ambiguity_confirmation_20261229
binary=build/benchmarks/confirmation/native
training=$1
result=$2
test ! -e "$result"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B "$d/score.py" "$binary" "$training" "$result"
python3 -B "$d/verify_scan.py" "$training" > "$result/scan.json"
python3 -B "$d/guard_audit.py" "$training" > "$result/guard_scan.json"
cat "$result/scan.json" "$result/guard_scan.json"
python3 -B "$d/detail.py" "$training" "$result" > "$result/detail.json"
