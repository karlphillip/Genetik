# Reproduction commands

Reference source: `investigation/nonlinear-pooled-confirmation-20261228` at
`d917975eeb82be2e59c161a2e8cc929d34656e98`. Production reference:
`64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`.

The commands below are the documented one-pass ARM64 procedure. Use a new,
empty persistent output directory and do not retry an ID after a partial run.
No assessment rows are available to training or proposal selection.

```bash
set -euo pipefail
git fetch origin investigation/nonlinear-pooled-confirmation-20261228
git worktree add --detach /path/to/pooled-reference d917975eeb82be2e59c161a2e8cc929d34656e98
cd /path/to/pooled-reference
repo=$PWD
src="$repo/benchmarks/engineering/nonlinear_pooled_confirmation_20261228"
bin="$PWD/build/benchmarks/pooled"
out="${GENETIK_DATA_ROOT:?}/pooled-identity-106000000-$(uname -m)-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$(dirname "$out")"
sha256sum --strict -c "$src/SHA256SUMS"
sha256sum --strict -c "$src/EVIDENCE.sha256"
timeout 150 bash "$src/build.sh" "$bin"
export GENETIK_FIXTURES="$bin/fixtures"
(cd "$src" && timeout 60 python3 -B -m unittest -v test_audit test_runner test_pool)
timeout 600 python3 -B "$src/confirm.py" train "$GENETIK_FIXTURES" "$out"
timeout 600 python3 -B "$src/confirm.py" score "$GENETIK_FIXTURES" "$out"
timeout 600 python3 -B "$src/confirm.py" verify "$GENETIK_FIXTURES" "$out"
python3 -B "$src/audit_results.py" "$out" "$out/records.json.gz"
python3 -B "$src/audit_results.py" "$out/records.json.gz" > "$out/offline_audit.json"
python3 -B "$src/compare.py" "$src/evidence/records.json.gz" "$out/records.json.gz" > "$out/portability.json"
```

The 48 corrected perturbed-dyadic controls are the `near_grid` rows inside the
240-ID frozen schedule. The pinned pooled package does not contain a
`control/README.md`; the separate `98000000` supplement described in the
predecessor's `control/README.md` is not part of this schedule and must not be
substituted or appended to this portability check.

`records.json.gz` contains frozen training decisions, raw receipts, assessed
per-ID results and summary. `audit_results.py` validates receipt/request/hash
binding, candidate order, deterministic training-only winner selection,
identity dispositions, summary fields and per-ID results without refitting.
The comparison script first audits both archives and then reports only
cross-host differences; it never combines CPU measurements across hosts.
