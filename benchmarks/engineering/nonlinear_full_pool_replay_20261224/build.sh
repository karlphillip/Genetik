#!/usr/bin/env bash
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
d=benchmarks/engineering/nonlinear_full_pool_replay_20261224
mkdir -p build/nonlinear-full-pool
trace_rev=fec7d48342e081314035a360cc64a17eaf7210b6
trace_headers=build/nonlinear-full-pool/trace-headers
mkdir -p "$trace_headers"
git archive "$trace_rev" genetik | tar -xf - -C "$trace_headers"
base=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik -I"$d")
trace=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -I"$trace_headers/genetik" -Igenetik -I"$d")
"${CXX:-g++}" "${trace[@]}" -DGENETIK_ENABLE_BENCHMARK_TRACE "$d/trace_driver.cpp" -o build/nonlinear-full-pool/trace_driver
"${CXX:-g++}" "${base[@]}" "$d/fresh_pair_screen.cpp" -o build/nonlinear-full-pool/pair_screen
"${CXX:-g++}" "${base[@]}" "$d/probe_fresh.cpp" -o build/nonlinear-full-pool/probe_fresh
"${CXX:-g++}" "${base[@]}" "$d/refit_contract_tests.cpp" -o build/nonlinear-full-pool/refit_contract_tests
printf 'Built strict-FP optimized diagnostic binaries under build/nonlinear-full-pool/\n'
