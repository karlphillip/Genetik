#!/usr/bin/env bash
# Run from the evidence checkout. Supply a separate checkout of the native reference.
set -euo pipefail
cd "$(dirname "$0")/../../.."
d="$PWD/benchmarks/engineering/guarded_coefficient_api_20261230"
ref=$(realpath "${1:?native reference checkout}")
r="$ref/benchmarks/engineering/native_coefficient_guard_20261230"
w=$(realpath "${2:?qualification build directory}")
mode=${3:?verify, release, sanitize or tsan}
test "$(git -C "$ref" rev-parse HEAD)" = 660d10cf9b0ae5ae13bdf96be51a497364f29597
test -z "$(git -C "$ref" status --porcelain --untracked-files=no)"
test -z "$(git status --porcelain --untracked-files=no)"
git diff --exit-code 2bb577fb32ebff4652c3c8640079bbd1d220b03c -- genetik tests examples CMakeLists.txt cmake scripts
unset CONFIRM_DATA
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 TSAN_OPTIONS=halt_on_error=1
(cd "$d" && sha256sum --strict -c SHA256SUMS)
(cd "$r" && sha256sum --strict -c SHA256SUMS)
mkdir "$w/$mode"
here="$w/$mode"
if [[ $mode == verify ]]; then
    bash "$r/fixtures.sh" "$w/fixtures"
    python3 -B "$d/test_panel_check.py"
    for kind in release sanitize; do
        for panel in audit confirmation; do
            timeout 90 python3 -B "$d/panel_check.py" "$panel" "$r" "$w/fixtures" \
                "$d/records/$kind/$panel" verify
        done
    done
    exit 0
fi
test -d "$w/fixtures/confirmation"
compiler=${CXX:-g++}
"$compiler" --version
common=(-std=c++20 -ffp-contract=off -fno-fast-math -pthread "-I$w/relocated/include/Genetik" -Wall -Wextra -Wpedantic -Werror)
case $mode in
    release)
        timeout 120 cmake -S . -B "$here/build" -DCMAKE_BUILD_TYPE=Release -DGENETIK_WARNINGS_AS_ERRORS=ON
        timeout 480 cmake --build "$here/build" -j2 --target genetik_guarded_coefficient_refinement_tests genetik_guarded_coefficient_refinement_quickstart
        (cd "$here/build" && ctest -R '^genetik_guarded_coefficient_refinement_' --output-on-failure)
        (cd "$here/build" && ctest --show-only=json-v1) >"$here/manifest.json"
        python3 -B scripts/check_ci_manifest.py "$here/manifest.json"
        cmake --install "$here/build" --prefix "$here/prefix"
        test ! -e "$w/relocated"
        mv "$here/prefix" "$w/relocated"
        cp -r tests/installed "$here/consumer"
        cp -r examples/quickstarts tests/oop_consumer "$here/consumer/"
        timeout 120 cmake -S "$here/consumer" -B "$here/external" \
            -DCMAKE_PREFIX_PATH="$w/relocated" -DEXPECTED_PREFIX="$w/relocated"
        timeout 1200 cmake --build "$here/external" -j2 --target installed_consumer \
            guarded_coefficient_refinement_quickstart coefficient_reconstruction_quickstart
        timeout 90 "$here/external/installed_consumer"
        timeout 30 "$here/external/quickstarts/guarded_coefficient_refinement_quickstart"
        timeout 30 "$here/external/quickstarts/coefficient_reconstruction_quickstart"
        flags=(-O3 -DNDEBUG)
        ;;
    sanitize|tsan)
        test -f "$w/relocated/include/Genetik/GuardedCoefficientRefinement.hpp"
        flags=(-fno-omit-frame-pointer -fno-sanitize-recover=all -no-pie)
        if [[ $mode == sanitize ]]; then
            flags+=(-O1 -fsanitize=address,undefined)
        else
            flags+=(-O0 -fsanitize=thread)
        fi
        timeout 480 "$compiler" "${common[@]}" "${flags[@]}" tests/guarded_coefficient_refinement.cpp \
            tests/installed/guarded_coefficient_refinement_peer.cpp -o "$here/contracts"
        timeout 180 "$here/contracts"
        if [[ $mode == tsan ]]; then exit 0; fi
        ;;
    *) exit 2 ;;
esac
test -f "$w/relocated/include/Genetik/GuardedCoefficientRefinement.hpp"
timeout 480 "$compiler" "${common[@]}" "${flags[@]}" "$d/driver.cpp" -o "$here/driver"
for panel in audit confirmation; do
    out="$here/$panel"
    timeout 1260 python3 -B "$d/panel_check.py" "$panel" "$r" "$w/fixtures" "$out" "$mode" "$here/driver"
    timeout 90 python3 -B "$d/panel_check.py" "$panel" "$r" "$w/fixtures" "$out" verify "$here/driver"
    cmp "$out/summary.json" "$d/records/$mode/$panel/summary.json"
done
