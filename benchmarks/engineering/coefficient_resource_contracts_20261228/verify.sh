#!/usr/bin/env bash
# Read pinned Git inputs. Run only contract tests and archived rescoring.
set -euo pipefail
export LC_ALL=C
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
cd "$root"
old=bda31ad0357468ffa5529dd1e2f1eff5be47a441
first=d917975eeb82be2e59c161a2e8cc929d34656e98
arm=de26d3da83a215ea636a5f70c283df9c2b68259f
pkg=benchmarks/engineering/native_coefficient_reconstruction_20261228
dest="$root/build/benchmarks"
mkdir -p "$dest"
work=$(mktemp -d "$dest/contracts.XXXXXXXX")
echo "Output directory $work"
mkdir "$work/inputs"
git archive --format=tar "$old:$pkg" | tar -xf - -C "$work/inputs"
git show "$first:benchmarks/engineering/nonlinear_pooled_confirmation_20261228/evidence/records.json.gz" > "$work/first.gz"
if [[ $# = 0 ]]; then
    git show "$arm:benchmarks/engineering/native_coefficient_portability_results_20261228/evidence/arm64-records.json.gz" > "$work/arm64.gz"
else
    # Sparse checkouts can supply the identical SHA-256-pinned Git blob directly.
    test "$#" -eq 1
    cp "$1" "$work/arm64.gz"
fi
cd "$work"
echo '941e9cf1a87e20fe362d20b9d1db72887cc4414582130673a9cc23ff0c84fbcc  first.gz' | sha256sum --strict -c -
echo 'b31116ca10c70d93e728ef49c1e93b15c011f9917a180b5c75e45c862c9db406  arm64.gz' | sha256sum --strict -c -
cd inputs
sha256sum --strict --quiet -c SHA256SUMS
sha256sum --strict --quiet -c EVIDENCE.sha256
python3 -B audit_results.py | diff -u evidence/audit.json -
python3 -B audit_results.py "$work/arm64.gz" > "$work/arm64-audit.json"
cd "$here"
"${CXX:-g++}" --version | head -1
python3 --version
timeout 240 bash compare_prior.sh "$work" "$work/inputs" | tee "$work/previous.log"
timeout 360 bash build.sh "$work" "$work/inputs"
for test in contracts capacity boundaries allocations; do
    timeout 60 "$work/$test"
done | tee "$work/revised.log"
(cd "$work/inputs"; GENETIK_FIXTURES="$work/fixtures" timeout 60 python3 -B -m unittest -q test_audit test_runner test_pool)
timeout 240 python3 -B replay.py "$work/inputs" "$work" "$work/first.gz" "$work/arm64.gz" "$work/replay" | tee "$work/replay.log"
