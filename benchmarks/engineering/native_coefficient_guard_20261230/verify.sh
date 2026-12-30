#!/usr/bin/env bash
# No training or coefficient search. Recheck a closed output bundle.
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=benchmarks/engineering/native_coefficient_guard_20261230
b="$PWD/build/benchmarks/native"
fixtures=${1:?fixtures root}
records=${2:?raw output root}
dest=${3:?new output directory}
unset CONFIRM_DATA
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir "$dest"
cmp "$fixtures/audit/native.cpp" "$fixtures/confirmation/native.cpp"
timeout 180 "${CXX:-g++}" -std=c++20 -ffp-contract=off -fno-fast-math -pthread \
   -Igenetik -Wall -Wextra -Wpedantic -Werror -O3 -DNDEBUG "$fixtures/confirmation/native.cpp" -o "$b/score"
for panel in audit confirmation; do
    timeout 240 python3 -B "$d/audit.py" "$panel" "$fixtures/$panel" "$b/score" "$records" "$dest"
    cmp "$d/evidence/$panel/cases.csv" "$dest/$panel/cases.csv"
done
