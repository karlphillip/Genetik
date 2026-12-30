#!/usr/bin/env bash
set -euo pipefail
pkg=$(cd "$(dirname "$0")" && pwd)
repo=$(git rev-parse --show-toplevel)
base=7f9e845780d1c9442822dccf1d1a2b0dedd38aab
out=${1:?pass a new output directory}
mkdir "$out"
out=$(cd "$out" && pwd)
git -C "$repo" archive --prefix=genetik/ "$base:genetik" | tar -xf - -C "$out"
cp "$pkg/frozen/build-source/screen.cpp" "$pkg/frozen/build-source/fixtures.py" \
   "$pkg/frozen/build-source/controls.json" "$out/"
stage="$pkg/frozen/stage"
flags=(-std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread
       -Wall -Wextra -Wpedantic -Werror -I"$stage" -I"$out/genetik")
"${CXX:-g++}" "${flags[@]}" "$stage/selector_test.cpp" -o "$out/selector_test"
"$out/selector_test"
"${CXX:-g++}" "${flags[@]}" "$out/screen.cpp" -o "$out/worker"
"$out/worker" contracts
sha256sum "$out/worker" "$out/screen.cpp" "$out/fixtures.py" \
          "$out/controls.json" "$out/selector_test"
