#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$1")
out=$(realpath -m "$2")
mkdir "$out"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread "-I$root/genetik" "-I$src/frozen")
for name in fixtures dictionary public_probe; do
    g++ "${flags[@]}" "$src/$name.cpp" -o "$out/$name"
done
