#!/usr/bin/env bash
# Usage: build_runtime.sh <E> <V> <G> <C> <T> <H> <new-build-dir>
set -euo pipefail
E=$(realpath "$1"); V=$(realpath "$2"); G=$(realpath "$3")
C=$(realpath "$4"); T=$(realpath "$5"); H=$(realpath "$6")
B=$(realpath -m "$7")
test "$(git -C "$V" rev-parse HEAD)" = 99590a81a35dcda978ef552615bf811536f96e1a
test "$(git -C "$G" rev-parse HEAD)" = 5dee970c27ec0b82751a8c4c743ec1e52aca0c78
test "$(git -C "$C" rev-parse HEAD)" = 518dbb1853c9598e67c26af2b73f223f7b995955
test "$(git -C "$T" rev-parse HEAD)" = eacb10ba445b04a2463d6d200517d5722959c8cb
test "$(git -C "$H" rev-parse HEAD)" = fec7d48342e081314035a360cc64a17eaf7210b6
mkdir "$B"
python3 -B "$G/benchmarks/engineering/nonlinear_gradient_confirmation_20261225/prepare.py" \
  "$C/benchmarks/engineering/nonlinear_full_pool_replay_20261224" \
  "$T/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225" "$B/src"
python3 -B "$V/benchmarks/engineering/nonlinear_domain_selection_20261225/stage.py" \
  "$B/src" "$B/variants"
python3 -B "$E/prepare.py" "$B/variants" "$B/shared"
python3 -B "$E/fresh.py" "$B/src" "$B/variants" "$B/fresh"
cmp "$E/schedule.tsv" "$B/fresh/schedule.tsv"
mkdir "$B/bin"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread)
compiler=$(command -v g++)
"$compiler" --version
"$compiler" "${flags[@]}" -DGENETIK_ENABLE_BENCHMARK_TRACE -I"$H/genetik" \
  "$C/benchmarks/engineering/nonlinear_full_pool_replay_20261224/trace_driver.cpp" \
  -o "$B/bin/trace_driver"
"$compiler" "${flags[@]}" -I"$G/genetik" "$B/src/fresh_pair_screen.cpp" -o "$B/bin/original"
for unit in product random; do
  for folder in variants shared; do
    "$compiler" "${flags[@]}" -I"$G/genetik" -I"$B/$folder" \
      "$B/$folder/$unit.cpp" -o "$B/bin/$unit-$folder"
  done
done
"$compiler" "${flags[@]}" -I"$G/genetik" -I"$B/fresh" "$B/fresh/guard.cpp" -o "$B/bin/guard"
"$compiler" "${flags[@]}" -I"$G/genetik" "$B/fresh/domain_batch.cpp" -o "$B/bin/domain_batch"
"$compiler" "${flags[@]}" -I"$G/genetik" "$B/variants/guard.cpp" -o "$B/bin/guard-archived"
"$compiler" "${flags[@]}" -I"$G/genetik" "$B/src/domain_batch.cpp" -o "$B/bin/domain-archived"
"$compiler" "${flags[@]}" "$E/contracts.cpp" -o "$B/bin/contracts"
"$B/bin/contracts"
"$compiler" "${flags[@]}" -I"$H/genetik" -I"$B/fresh" "$E/seed_contract.cpp" -o "$B/bin/check-ids"
"$B/bin/check-ids"
cp "$B/bin/product-shared" "$B/bin/product"
cp "$B/bin/random-shared" "$B/bin/random"
cp "$B/bin/product-variants" "$B/bin/product-separate"
cp "$B/bin/random-variants" "$B/bin/random-separate"
printf 'compiler=%s\nflags=%s\n' "$("$compiler" --version | head -1)" "${flags[*]}" > "$B/build-info.txt"
lscpu | sed -n 's/^Model name:[[:space:]]*//p' | head -1 >> "$B/build-info.txt"
(cd "$B" && sha256sum bin/* src/* variants/{product.cpp,random.cpp,guard.cpp} \
  shared/{product.cpp,random.cpp} fresh/{guard.cpp,domain_batch.cpp}) >> "$B/build-info.txt"
echo "runtime build ready: $B"
