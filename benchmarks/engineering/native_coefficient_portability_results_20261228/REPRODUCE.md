# Reproduction

The qualification schedule is 116000000–116000239. To reproduce it, use a
fresh durable output directory exactly once; do not repeat or replace failed
IDs. The commands below rebuild only benchmark-local executables and run the
published production-stage scripts. They do not change production code.

```bash
set -euo pipefail
git fetch origin investigation/native-coefficient-reconstruction-20261228
git worktree add --detach /tmp/genetik-native-probe \
  bda31ad0357468ffa5529dd1e2f1eff5be47a441
cd /tmp/genetik-native-probe
src=benchmarks/engineering/native_coefficient_reconstruction_20261228
bin="$PWD/build/benchmarks/native-arm64"
out="${GENETIK_DATA_ROOT:?}/native-coefficient-116000000-$(uname -m)-$(date +%s)"
cd "$src"
sha256sum --strict -c SHA256SUMS
sha256sum --strict -c EVIDENCE.sha256
python3 -B audit_results.py | diff -u evidence/audit.json -
timeout 150 bash build.sh "$bin"
timeout 30 "$bin/contracts"
export GENETIK_FIXTURES="$bin/fixtures"
timeout 60 python3 -B -m unittest -v test_audit test_runner test_pool

# The old archive comparison is intentionally expected to return 1 on ARM64
# because exact x86-versus-ARM floating scores differ. Preserve its JSON and
# exit code. This is diagnostic only; do not continue if structure/admission
# differences or assessment mismatches occur.
git show d917975eeb82be2e59c161a2e8cc929d34656e98:\
  benchmarks/engineering/nonlinear_pooled_confirmation_20261228/evidence/records.json.gz \
  > "$bin/old.json.gz"
set +e
timeout 240 python3 -B native.py "$bin/fixtures" "$bin/old.json.gz" \
  > "$bin/archived-native.json"
old_rc=$?
set -e
echo "$old_rc" > "$bin/archived-native.exit-code"

# One invocation of every scheduled fit, followed by scoring and verification.
timeout 600 python3 -B confirm.py train "$bin/fixtures" "$out"
sha256sum "$out"/{freeze.json,training.jsonl}
timeout 600 python3 -B confirm.py score "$bin/fixtures" "$out"
timeout 600 python3 -B confirm.py verify "$bin/fixtures" "$out"
python3 -B audit_results.py "$out" "$out/records.json.gz"
python3 -B audit_results.py "$out/records.json.gz"
python3 -B compare_hosts.py evidence/records.json.gz "$out/records.json.gz"
```

Instrumented contract checks (separate binaries):

```bash
flags=(-std=c++20 -pthread -O1 -g0 -ffp-contract=off -fno-fast-math \
       -fno-omit-frame-pointer -I../../../genetik)
g++ "${flags[@]}" -fsanitize=address,undefined contracts.cpp link.cpp \
  -o "$bin/asan"
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
  timeout 60 "$bin/asan"
g++ "${flags[@]}" -fsanitize=thread contracts.cpp link.cpp -o "$bin/tsan"
TSAN_OPTIONS=halt_on_error=1 timeout 60 "$bin/tsan"
```

The scheduled fit output archive is the authoritative per-case evidence.
Never reuse the IDs for a second run. `compare_hosts.py` is intentionally
descriptive: report every changed field and inspect candidate eligibility,
choices, assessments and witness dispositions rather than treating a passing
aggregate alone as proof of portability.
