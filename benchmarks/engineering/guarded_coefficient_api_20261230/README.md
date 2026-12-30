# Reproduce guarded coefficient refinement

[Results](REPORT.md) · [ARM64 assignment](JETSON_TASK.md) · [API](../../../docs/GUARDED_COEFFICIENT_REFINEMENT.md)

The evidence commit is a direct child of the API candidate. Start at the root
of its clean detached checkout. The native reference and fixture sources come
from Git. No manual file transfer or system installation is needed. Use Linux,
Bash, Git, CMake, GCC with C++20 and sanitizers, GNU coreutils and Python 3.12
with the same SymPy and mpmath dependencies as the earlier study. The CPU
limit and timing fields refer to the worker in each panel. Use a fresh directory
for the whole qualification.

## Verify the archived results without running refinement

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset CONFIRM_DATA
api=2bb577fb32ebff4652c3c8640079bbd1d220b03c
base=7f9e845780d1c9442822dccf1d1a2b0dedd38aab
ref=660d10cf9b0ae5ae13bdf96be51a497364f29597
test "$(git rev-parse HEAD^)" = "$api"
test "$(git rev-parse HEAD^^)" = "$base"
git fetch origin investigation/native-coefficient-guard-20261230 \
  investigation/coefficient-ambiguity-20261229 investigation/ambiguity-confirmation-20261229
d=benchmarks/engineering/guarded_coefficient_api_20261230
mkdir -p build/benchmarks
w=$(mktemp -d "$PWD/build/benchmarks/guarded.XXXXXXXX")
printf 'Working folder %s\n' "$w"
git worktree add --detach "$w/ref" "$ref"
test "$(git -C "$w/ref" rev-parse HEAD^)" = "$base"
uname -m
"${CXX:-g++}" --version
cmake --version
python3 -B -c 'import sys,mpmath,sympy;print(sys.version,mpmath.__version__,sympy.__version__)'
bash "$d/qualify.sh" "$w/ref" "$w" verify 2>&1 | tee "$w/verify.log"
```

This extracts the data snapshots at
`75a1887baa50634879120dc8383cfa5177c00b47` and
`46551de34d3826f9142d9febd0e41a01f8c483fa`, checks the manifests,
tests corruption handling and compares both saved API builds against the
native reference. The reference material is read from the pinned worktree.
Use the same shell for the remaining commands.

## Exercise the installed public header

```bash
bash "$d/qualify.sh" "$w/ref" "$w" release 2>&1 | tee "$w/release.log"
bash "$d/qualify.sh" "$w/ref" "$w" sanitize 2>&1 | tee "$w/sanitize.log"
bash "$d/qualify.sh" "$w/ref" "$w" tsan 2>&1 | tee "$w/tsan.log"
```

Release runs the two registered focused CTests, checks the portable CTest
manifest, installs into scratch and moves that prefix. It builds and runs
the external multi-translation-unit consumer and two quickstarts. The
Release driver then checks all returned models through the relocated header.
The two diagnostic modes use that same prefix. ASan/UBSan runs the contracts
and both complete panels in slices of at most 16 calls. Leak detection is off.
TSan runs the concurrent contract at `-O0`. See [the script](qualify.sh)
for exact flags and phase timeouts.

Release workers have 180 CPU seconds, 300 elapsed seconds and 512 MiB of
address space per panel. ASan reserves large virtual ranges, so its worker
has no such address-space limit. Each sanitizer slice has at most 180 CPU
and 180 elapsed seconds. The whole sanitizer replay for **each** panel has
900 CPU and 1,200 elapsed seconds. The driver is serial. On any failure
preserve the directory and record the failing command. No script resumes
a partial panel or reuses a completed mode directory.

## Optional independent score and witness audit

The API comparison checks the actual selected expression text against
the pinned native records. To regenerate all of the associated assessment
scores and identity dispositions from those pinned selections, run the
earlier offline verifier. It never fits an expression.

```bash
r="$w/ref/benchmarks/engineering/native_coefficient_guard_20261230"
mkdir -p "$w/ref/build/benchmarks/native"
bash "$r/verify.sh" "$w/fixtures" "$r/evidence" "$w/audited" 2>&1 | tee "$w/audit.log"
```

## Record format

Each `records.jsonl.gz` contains ordered `[case, result]` records. The result
array holds reason, selected expression, incumbent training matches, layouts,
pruned literals, native validation rows, guard comparisons in rows, guard
trials, collisions, independent mode, tied mode, incumbent rows, finite probes,
total row evaluations, and the replacement flag. Each mode contains candidate
count, compared rows, derivative rows, completed QR updates and matching hits.
The accompanying metadata binds the worker binary, raw input packet, uncompressed
output, call blocks and process measurements. Proof counts are joined from
the independently audited reference after exact selection parity. The driver
has no access to targets outside the training packet or to the expected
decisions. An upstream refusal has no API record.

Join each independently audited expression back to the public observations.
The first command checks the published API records. The second checks the
Jetson output. Both require the offline audit above.

```bash
python3 -B "$d/proof_audit.py" "$d/records" "$w/audited" >"$w/saved.json"
cmp "$d/attribution.json" "$w/saved.json"
python3 -B "$d/proof_audit.py" "$w" "$w/audited" >"$w/live.json"
cmp "$d/attribution.json" "$w/live.json"
```
