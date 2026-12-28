#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
OUT=${1:?build output directory required}
mkdir -p "$OUT"
g++ -std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off -fno-fast-math \
  -Wall -Wextra -Wpedantic -I"$ROOT/genetik" \
  "$(dirname "$0")/fixtures.cpp" -o "$OUT/fixtures"
