#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=benchmarks/engineering/guarded_intercept_20261230
b=build/benchmarks/guarded_intercept
mkdir -p "$b"
flags=(-std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror -Igenetik)
timeout 180 "${CXX:-g++}" "${flags[@]}" "$d/baseline_screen.cpp" -o "$b/screen_n"
timeout 180 "${CXX:-g++}" "${flags[@]}" "$d/screen.cpp" -o "$b/screen_p"
printf '%s\n' "$b/screen_n" "$b/screen_p"
