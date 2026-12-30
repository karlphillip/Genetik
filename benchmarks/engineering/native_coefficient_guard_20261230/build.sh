#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=benchmarks/engineering/native_coefficient_guard_20261230
b=build/benchmarks/native
mkdir -p "$b"
common=(-std=c++20 -ffp-contract=off -fno-fast-math -pthread -Igenetik -Wall -Wextra -Wpedantic -Werror)
case ${1:-release} in
  release) flags=(-O3 -DNDEBUG); suffix=;;
  sanitize) flags=(-O1 -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie); suffix=_asan;;
  *) exit 2;;
esac
for src in driver tests; do
    timeout 240 "${CXX:-g++}" "${common[@]}" "${flags[@]}" "$d/$src.cpp" -o "$b/$src$suffix"
done
