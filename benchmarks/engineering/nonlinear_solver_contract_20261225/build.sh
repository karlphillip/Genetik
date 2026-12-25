#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$1")
out=$(realpath -m "$2")
mkdir "$out"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread "-I$root/genetik")
g++ "${flags[@]}" -c "$src/NonlinearPair.cpp" -o "$out/solver.o"
g++ "${flags[@]}" "$src/probe.cpp" "$out/solver.o" -o "$out/probe"
g++ "${flags[@]}" "$src/fixtures.cpp" -o "$out/fixtures"
g++ "${flags[@]}" "$src/contracts.cpp" "$out/solver.o" -o "$out/contracts"
"$out/contracts"
g++ "${flags[@]}" "$src/example.cpp" "$out/solver.o" -o "$out/example"
"$out/example"
