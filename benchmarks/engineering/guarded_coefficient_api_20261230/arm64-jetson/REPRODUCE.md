# Reproduce the ARM64 qualification

This procedure uses the published evidence checkout and native reference
commit. It runs only the two existing archived panels. It generates no datasets
and starts no evolutionary search.

```bash
set -euo pipefail
repo_url=https://github.com/karlphillip/Genetik.git
api=2bb577fb32ebff4652c3c8640079bbd1d220b03c
base=7f9e845780d1c9442822dccf1d1a2b0dedd38aab
refsha=660d10cf9b0ae5ae13bdf96be51a497364f29597
evidence=d4b69ac384b35c895b0cea8135bf6c3af72f8472
mkdir -p "$HOME/guarded-qualification"
cd "$HOME/guarded-qualification"
git clone "$repo_url" Genetik
cd Genetik
git fetch origin proposal/guarded-coefficient-refinement-20261230 investigation/guarded-coefficient-api-20261230 investigation/native-coefficient-guard-20261230
git worktree add --detach "$HOME/guarded-qualification/evidence" "$evidence"
git worktree add --detach "$HOME/guarded-qualification/native" "$refsha"
test "$(git -C "$HOME/guarded-qualification/evidence" rev-parse HEAD^)" = "$api"
test "$(git -C "$HOME/guarded-qualification/evidence" rev-parse HEAD^^)" = "$base"
test "$(git -C "$HOME/guarded-qualification/native" rev-parse HEAD^)" = "$base"

d="$HOME/guarded-qualification/evidence/benchmarks/engineering/guarded_coefficient_api_20261230"
w=$(mktemp -d "$HOME/guarded-qualification/qualification.XXXXXXXX")
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset CONFIRM_DATA
bash "$d/qualify.sh" "$HOME/guarded-qualification/native" "$w" verify 2>&1 | tee "$w/verify.log"
bash "$d/qualify.sh" "$HOME/guarded-qualification/native" "$w" release 2>&1 | tee "$w/release.log"
ref="$HOME/guarded-qualification/native/benchmarks/engineering/native_coefficient_guard_20261230"
mkdir -p "$HOME/guarded-qualification/native/build/benchmarks/native"
bash "$ref/verify.sh" "$w/fixtures" "$ref/evidence" "$w/audited" 2>&1 | tee "$w/audit.log"
python3 -B "$d/proof_audit.py" "$d/records" "$w/audited" >"$w/saved.json"
cmp "$d/attribution.json" "$w/saved.json"
bash "$d/qualify.sh" "$HOME/guarded-qualification/native" "$w" sanitize 2>&1 | tee "$w/sanitize.log"
python3 -B "$d/proof_audit.py" "$w" "$w/audited" >"$w/live.json"
cmp "$d/attribution.json" "$w/live.json"
bash "$d/qualify.sh" "$HOME/guarded-qualification/native" "$w" tsan 2>&1 | tee "$w/tsan.log"
```

The `verify`, `release`, `sanitize` and `tsan` modes use the checked-in
qualification script and its caps. Release uses one worker per panel. The
sanitizer mode executes every case in slices of at most 16 calls and checks
the decompressed output against Release. The external installed-package prefix
is moved before the consumer build. TSan runs only the API concurrency
contract.

For the independent saved-panel scoring and restricted identity/witness audit,
`$HOME/guarded-qualification/native/benchmarks/engineering/native_coefficient_guard_20261230/verify.sh`
regenerates the scored case tables from archived artifacts. It does not fit
models. The qualification's `proof_audit.py` then joins those scores to exact
public API expression selections.

## Files

- `records/release/{audit,confirmation}/`: complete Release public API records,
  summary and worker metadata.
- `records/sanitize/{audit,confirmation}/`: full chunked ASan/UBSan records,
  summary and per-slice timing metadata.
- `scores/{audit,confirmation}/`: independently regenerated scored cases and
  summaries.
- `proof-attribution.json`: attribution reproduced from saved and live records.
- `SHA256SUMS`: checksums of this sanitized evidence.
