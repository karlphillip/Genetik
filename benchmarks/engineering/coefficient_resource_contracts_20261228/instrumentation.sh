#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
cd "$here"
mkdir -p "$out"
flags=(-std=c++20 -pthread -O1 -g0 -ffp-contract=off -fno-fast-math -fno-omit-frame-pointer -I"$root/genetik")
compiler=${CXX:-g++}
# allocations.cpp deliberately replaces operator new and runs separately.
for name in contracts boundaries capacity; do
    extra=()
    if [ "$name" = contracts ]; then extra=(link.cpp); fi
    "$compiler" "${flags[@]}" -fsanitize=address,undefined "$name.cpp" "${extra[@]}" -o "$out/asan-$name"
    UBSAN_OPTIONS=halt_on_error=1 timeout 60 "$out/asan-$name"
done
"$compiler" "${flags[@]}" -fsanitize=thread contracts.cpp link.cpp -o "$out/tsan"
TSAN_OPTIONS=halt_on_error=1 timeout 60 "$out/tsan"
