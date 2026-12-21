#!/usr/bin/env bash
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
base=${GENETIK_QUAL_BASE:-9ad6f5d21f4142f2928ecf7a1a70624696b0ce38}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/base"
git -C "$repo" show "$base:genetik/ConstructiveInitializer.hpp" > "$work/base/ConstructiveInitializer.hpp"
source_file="$repo/benchmarks/engineering/constructive_resource_qualification_20261221/qualification_driver.cpp"
flags=(-std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread)
g++ "${flags[@]}" "$source_file" -I"$work/base" -I"$repo/genetik" -I"$repo" -o /tmp/constructive_qual_old_v2
g++ "${flags[@]}" "$source_file" -I"$repo/genetik" -I"$repo" -o /tmp/constructive_qual_new_v2
printf 'baseline=%s candidate=%s\n' /tmp/constructive_qual_old_v2 /tmp/constructive_qual_new_v2
