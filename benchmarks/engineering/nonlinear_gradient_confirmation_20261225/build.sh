#!/usr/bin/env bash
# Usage: bash build.sh <continuation checkout> <tolerance checkout> <new build dir>
set -euo pipefail
d=$(cd "$(dirname "$0")" && pwd)
ref=$(realpath "$1")
tol=$(realpath "$2")
test "$(git -C "$ref" rev-parse HEAD)" = 518dbb1853c9598e67c26af2b73f223f7b995955
test "$(git -C "$tol" rev-parse HEAD)" = eacb10ba445b04a2463d6d200517d5722959c8cb
out=$(realpath -m "$3")
mkdir "$out"
p="$ref/benchmarks/engineering/nonlinear_full_pool_replay_20261224"
r="$tol/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225"
python3 -B "$d/prepare.py" "$p" "$r" "$out/src"
cmp "$out/src/schedule.tsv" "$d/schedule.tsv"
cmp "$out/src/base.cpp" "$p/probe_fresh.cpp"
mkdir "$out/trace" "$out/base_headers"
git -C "$ref" archive fec7d48342e081314035a360cc64a17eaf7210b6 genetik | tar -xf - -C "$out/trace"
git -C "$ref" archive 28e9be6b5f930e6ea876e6fa4800df934cc769fb genetik | tar -xf - -C "$out/base_headers"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread)
inc="-I$out/base_headers/genetik"
compiler=$(command -v g++)
"$compiler" --version
"$compiler" "${flags[@]}" -I"$out/trace/genetik" -DGENETIK_ENABLE_BENCHMARK_TRACE \
    "$out/src/trace_driver.cpp" -o "$out/trace_driver"
for unit in fresh_pair_screen base gradient both domain_batch; do
    "$compiler" "${flags[@]}" "$inc" "$out/src/$unit.cpp" -o "$out/$unit"
done
"$compiler" "${flags[@]}" "$inc" -I"$out/src" "$d/seed_contract.cpp" -o "$out/seed_contract"
"$out/seed_contract"
