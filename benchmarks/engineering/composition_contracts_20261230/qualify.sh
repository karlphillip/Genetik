#!/usr/bin/env bash
# Run only engineering contracts and the two archived retry fixtures.
set -euo pipefail
export LC_ALL=C
unset PYTHONOPTIMIZE
here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
cd "$repo"
base=7f9e845780d1c9442822dccf1d1a2b0dedd38aab
bridge=0153fdb36ac2c8c96832b27be72aa8443acc64f5
arm=df0ee350768b489efc153a8e54ac32176a1e4c34
fixtures=f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93
old=benchmarks/engineering/intercept_retry_api_bridge_20261230
data=benchmarks/engineering/intercept_retry_confirmation_arm64_20261230/frozen/build-source
case $(uname -m) in
  aarch64) records="$arm:benchmarks/engineering/intercept_retry_api_bridge_arm64_20261230/results" ;;
  x86_64) records="$bridge:$old/x86_64" ;;
  *) echo "No archived host reference" >&2; exit 2 ;;
esac
out=$1
mkdir "$out"
out=$(cd "$out" && pwd)
mkdir -p build/benchmarks
work=$(mktemp -d "$repo/build/benchmarks/composition.XXXXXXXX")
mkdir "$work/original"
git archive --prefix=genetik/ "$base:genetik" | tar -xf - -C "$work"
for file in controls.json fixtures.py; do
    git cat-file blob "$fixtures:$data/$file" > "$work/$file"
done
git cat-file blob "$records/extra/records.jsonl.gz" > "$work/records.jsonl.gz"
for file in Composition.hpp worker.cpp contracts.cpp; do
    git cat-file blob "$bridge:$old/$file" > "$work/original/$file"
done
# Quoted includes resolve relative to the consumer's source directory first.
cp "$work/original/"{worker.cpp,contracts.cpp} "$work/"
cp "$here/"{Composition.hpp,focused.cpp} "$work/"
printf '%s\n' '#include "Composition.hpp"' \
    'auto entry() { return &genetik_experiment::fitNonlinearComposition; }' > "$work/other.cpp"
python3 -B - "$here" "$work" > "$work/example.in" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from retries import load_cases
sys.stdout.buffer.write(load_cases(Path(sys.argv[2]))[141900100][0])
PY
CXX=${CXX:-g++}
{
    uname -m
    git rev-parse HEAD
    "$CXX" --version
    python3 --version
    echo "$records"
    (cd "$work" && sha256sum original/* Composition.hpp focused.cpp fixtures.py controls.json records.jsonl.gz example.in)
    (cd "$here" && sha256sum qualify.sh retries.py)
} > "$out/build.txt"
cd "$work"
flags=(-std=c++20 -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra -Wpedantic -Werror -Igenetik)
rel=(-O3 -DNDEBUG)
debug=(-O0 -g0 -fno-omit-frame-pointer -fno-pie -no-pie -fno-sanitize-recover=all)
san=("${debug[@]}" -fsanitize=address,undefined)
export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 TSAN_OPTIONS=halt_on_error=1
failed=0
run() {
    local label=$1 rc=0
    shift
    (ulimit -t 900 && timeout -k 10 1200 "$@") > "$out/$label.out" 2> "$out/$label.err" || rc=$?
    if [[ $rc != 0 || -s "$out/$label.err" || ! -s "$out/$label.out" ]]; then failed=1; fi
    printf '%s\t%s\t%s\n' "$label" "$rc" "$(wc -c < "$out/$label.err")" | tee -a "$out/status.tsv"
}
pair() {
    local rc=0
    python3 -B "$here/retries.py" "$work" "$work/$1" "$out/$1" > "$out/$1.log" 2>&1 || rc=$?
    if [[ $rc != 0 ]]; then failed=1; fi
    printf '%s\t%s\t-\n' "$1" "$rc" | tee -a "$out/status.tsv"
}
# The two formerly incomplete original cases have priority and independent timers.
"$CXX" "${flags[@]}" "${san[@]}" original/worker.cpp -o original-san
pair original-san
"$CXX" "${flags[@]}" "${san[@]}" worker.cpp -o revised-san
pair revised-san
"$CXX" "${flags[@]}" "${rel[@]}" worker.cpp -o revised-release
pair revised-release
"$CXX" "${flags[@]}" "${rel[@]}" contracts.cpp other.cpp -o contracts
run prior-contracts ./contracts
"$CXX" "${flags[@]}" "${rel[@]}" focused.cpp -o release
"$CXX" "${flags[@]}" "${san[@]}" focused.cpp -o asan
for executable in release asan; do
    for test in limits edge concurrent; do
        run "$executable-$test" "./$executable" "$test" < example.in
    done
done
"$CXX" "${flags[@]}" "${debug[@]}" -fsanitize=thread focused.cpp -o tsan
run tsan-concurrent ./tsan concurrent < example.in
if [[ $failed == 0 ]]; then echo passed; else echo failed; fi > "$out/verdict.txt"
cd "$out"
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum --strict -c --quiet SHA256SUMS
cat verdict.txt
exit "$failed"
