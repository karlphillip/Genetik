# Reproduction on ARM64

Run from a clean checkout of commit `660d10cf9b0ae5ae13bdf96be51a497364f29597`.
The commands use only the two pinned archived panels and do not call the
upstream fitter or optimizer.

```bash
set -euo pipefail
git fetch origin investigation/native-coefficient-guard-20261230
git worktree add /tmp/Genetik-native-coefficient-guard-arm64 \
  660d10cf9b0ae5ae13bdf96be51a497364f29597
cd /tmp/Genetik-native-coefficient-guard-arm64
test "$(git rev-parse HEAD^)" = 7f9e845780d1c9442822dccf1d1a2b0dedd38aab
d=benchmarks/engineering/native_coefficient_guard_20261230
(cd "$d" && sha256sum --strict -c SHA256SUMS)
git fetch origin investigation/coefficient-ambiguity-20261229 \
  investigation/ambiguity-confirmation-20261229
mkdir -p build/benchmarks/native
w=$(mktemp -d "$PWD/build/benchmarks/native/verify.XXXXXXXX")
b="$PWD/build/benchmarks/native"
bash "$d/fixtures.sh" "$w/fixtures"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset CONFIRM_DATA
export PYTHONPATH="$PWD/benchmarks/engineering/equation_discovery_20261221/equation_witness"
bash "$d/build.sh" release
timeout 90 "$b/tests"
python3 -B "$d/test_panel.py"
(cd "$w/fixtures/audit" && python3 -B -m unittest -q test_guard test_polish test_audit)
(cd "$w/fixtures/confirmation" && python3 -B -m unittest -q test_guard test_polish test_confirmation)
(cd "$PYTHONPATH" && python3 -B -m unittest -q test_witness)

# Original offline records: scorer, witnesses, cases and summaries.
bash "$d/verify.sh" "$w/fixtures" "$d/evidence" "$w/offline"
for panel in audit confirmation; do
  cmp "$d/evidence/$panel/summary.json" "$w/offline/$panel/summary.json"
done

# The one live ARM64 differential batch (363 + 247 returned incumbents).
mkdir "$w/live"
for panel in audit confirmation; do
  for mode in native reference; do
    python3 -B "$d/panel.py" "$panel" "$w/fixtures/$panel" \
      "$b/driver" "$w/live" "$mode"
  done
done
bash "$d/verify.sh" "$w/fixtures" "$w/live" "$w/scored"

# ASan/UBSan contracts (full panel instrumentation has its own 180 s limit).
bash "$d/build.sh" sanitize
export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1
timeout 90 "$b/tests_asan"
```

The Release panel workers are serial and each is guarded by the published
180 CPU / 300 wall second native or 300 CPU / 450 wall second Python limit and
512 MiB address-space cap. The single run outputs in `raw/` and `scored/` are
the retained reference for exact ARM64 results. Their worker input digests,
worker hashes, output hashes, exit status, process CPU, elapsed time and RSS
are in each raw `meta.json`.

The full-panel ASan trace command in the upstream README exceeded its fixed
180-second subprocess timeout on this host. Do not silently lengthen that
check: full-panel sanitizer trace equality was not qualified. The contracts
plus 8-incumbent per-panel sanitizer smoke passed in this run; the Release
full-panel differential remains the authoritative all-case comparison.
