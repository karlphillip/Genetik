#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
d=benchmarks/engineering/deferred_single_20261229
b="$PWD/build/benchmarks/deferred"
compiler=${CXX:-g++}
flags=(-std=c++20 -g0 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik)
case "${1:-}" in
  release)
    timeout 360 "$compiler" -O3 "${flags[@]}" "$d/caps.cpp" -o "$b/caps"
    python3 -B "$d/smoke.py" "$b/screen" "$b/caps"
    for suite in coefficient_reconstruction nonlinear_pair; do
        src="$suite"
        if [ "$suite" = nonlinear_pair ]; then src=nonlinear_pair_regression; fi
        timeout 360 "$compiler" -O3 "${flags[@]}" "tests/$src.cpp" "tests/${suite}_peer.cpp" -o "$b/$suite"
        timeout 120 "$b/$suite"
    done
    ;;
  sanitize)
    timeout 360 "$compiler" -O1 "${flags[@]}" -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie "$d/screen.cpp" -o "$b/screen-asan"
    ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 python3 -B "$d/smoke.py" "$b/screen-asan"
    ;;
  *) echo "Use release or sanitize" >&2; exit 2 ;;
esac
