#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=benchmarks/engineering/guarded_intercept_20261230
b=build/benchmarks/guarded_intercept
bash "$d/build.sh"
"$b/screen_n" contracts
"$b/screen_p" contracts
g++ -std=c++20 -O1 -g -DNDEBUG -fno-fast-math -ffp-contract=off -pthread \
    -Wall -Wextra -Wpedantic -Werror -fsanitize=address,undefined \
    -fno-omit-frame-pointer -Igenetik "$d/screen.cpp" -o "$b/screen_p_asan"
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 \
    "$b/screen_p_asan" contracts
