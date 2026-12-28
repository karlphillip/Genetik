#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
prior=${2:?pinned benchmark directory}
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
mkdir -p "$out"
flags=(-std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -Wall -Wextra -Wpedantic -I"$root/genetik")
compiler=${CXX:-g++}
"$compiler" "${flags[@]}" "$prior/fixtures.cpp" -o "$out/fixtures"
"$compiler" "${flags[@]}" "$here/driver.cpp" -o "$out/driver"
"$compiler" "${flags[@]}" "$here/contracts.cpp" "$here/link.cpp" -o "$out/contracts"
for name in capacity boundaries allocations; do
    "$compiler" "${flags[@]}" "$here/$name.cpp" -o "$out/$name"
done
