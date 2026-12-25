#!/usr/bin/env bash
# Run from any directory. The reference argument is a pinned benchmark directory.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$1")
ref=$(realpath "$2")
out=$(realpath -m "$3")
mkdir "$out"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread "-I$root/genetik")
compiler=${CXX:-g++}
"$compiler" "${flags[@]}" "$src/contracts.cpp" "$src/second.cpp" -o "$out/contracts"
"$out/contracts"
"$compiler" "${flags[@]}" "$src/example.cpp" -o "$out/example"
"$out/example"
"$compiler" "${flags[@]}" "$src/probe.cpp" -o "$out/probe"
"$compiler" "${flags[@]}" "$ref/fixtures.cpp" -o "$out/fixtures"
"$compiler" "${flags[@]}" "$ref/probe.cpp" "$ref/NonlinearPair.cpp" -o "$out/original"
