#!/usr/bin/env bash
set -euo pipefail
out=${1:?output directory required}
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
mkdir -p "$out"
flags=(-std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -Wall -Wextra -Wpedantic -I"$root/genetik")
for name in driver fixtures; do
    g++ "${flags[@]}" "$here/$name.cpp" -o "$out/$name"
done
g++ "${flags[@]}" "$here/contracts.cpp" "$here/link.cpp" -o "$out/contracts"
