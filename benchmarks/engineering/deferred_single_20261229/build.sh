#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=benchmarks/engineering/deferred_single_20261229
b=build/benchmarks/deferred
mkdir -p "$b"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra -Wpedantic -Werror -Igenetik)
timeout 180 "${CXX:-g++}" "${flags[@]}" "$d/screen.cpp" -o "$b/screen"
