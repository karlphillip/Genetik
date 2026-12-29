#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=benchmarks/engineering/ambiguity_confirmation_20261229
b=build/benchmarks/confirmation
mkdir -p "$b"
flags=(-std=c++20 -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra -Wpedantic -Werror -Igenetik)
case "${1:-}" in
  release) timeout 180 "${CXX:-g++}" -O3 -DNDEBUG "${flags[@]}" "$d/native.cpp" -o "$b/native";;
  sanitize) timeout 240 "${CXX:-g++}" -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie "${flags[@]}" "$d/native.cpp" -o "$b/asan";;
  *) exit 2;;
esac
if [[ $1 == release ]]; then
    timeout 240 "${CXX:-g++}" "${flags[@]}" -O3 -DNDEBUG "$d/screen.cpp" -o "$b/screen"
else
    timeout 300 "${CXX:-g++}" "${flags[@]}" -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie "$d/screen.cpp" -o "$b/asan_screen"
fi
