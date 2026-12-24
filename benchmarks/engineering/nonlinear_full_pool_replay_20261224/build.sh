#!/usr/bin/env bash
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
d=benchmarks/engineering/nonlinear_refit_budget_20261224/fresh
mkdir -p build
trace_rev=fec7d48342e081314035a360cc64a17eaf7210b6
trace_headers=build/nonlinear-refit-trace-headers
mkdir -p "$trace_headers"
git archive "$trace_rev" genetik | tar -xf - -C "$trace_headers"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -I"$trace_headers/genetik" -Igenetik)
g++ "${flags[@]}" -DGENETIK_ENABLE_BENCHMARK_TRACE "$d/trace_driver.cpp" -o build/trace_driver
g++ "${flags[@]}" "$d/pair_screen.cpp" -o build/pair_screen
g++ "${flags[@]}" "$d/probe_fresh.cpp" -o build/probe_fresh
g++ "${flags[@]}" "$d/refit_contract_tests.cpp" -o build/refit_contract_tests
printf 'Built strict-FP optimized diagnostic binaries under build/\n'
