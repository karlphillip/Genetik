#!/usr/bin/env bash
# Build the same probes against the archived header before applying the revision.
set -euo pipefail
out=${1:?build directory}
prior=${2:?pinned benchmark directory}
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
flags=(-std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -Wall -Wextra -Wpedantic -I"$root/genetik" -I"$prior")
mkdir -p "$out/previous"
for name in allocations capacity; do
    cp "$here/$name.cpp" "$out/previous/$name.cpp"
    "${CXX:-g++}" "${flags[@]}" -DPRIOR_VERSION "$out/previous/$name.cpp" -o "$out/previous/$name"
done
timeout 30 "$out/previous/capacity" --historical
if timeout 30 "$out/previous/capacity" > "$out/previous/over-cap.log" 2>&1; then
    echo "expected prior header to accept oversized limit" >&2
    exit 1
else
    test "$?" -eq 1
    grep -Fx 'over-cap configuration accepted' "$out/previous/over-cap.log"
fi
timeout 30 "$out/previous/allocations"
