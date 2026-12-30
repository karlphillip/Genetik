# ARM64 follow-up for the profiled composition retry

Work on `karlphillip/Genetik`. Use the exact source SHA in the accompanying assignment. Read the repo instructions and [contract notes](README.md). Keep this a bounded engineering qualification. Preserve all prior evidence and worktrees. No changes to installed headers, search defaults or the reference branch. Do not open a PR or merge.

## Scope

The original 164 Release output comparisons are complete. Do not invoke the original `qualify.sh`, the 768-case study, fresh datasets, upstream fitting panels or assessment scoring. Test the two previously incomplete synthetic retry fixtures and focused C++ contract tests only. No installation, services, elevated permissions or user-provided files are needed.

1. Fetch `origin/main` and the named investigation refs below. Verify the assigned handoff commit, its direct parent `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`, and isolation of the diff under `benchmarks/engineering/composition_contracts_20261230`. Report any movement of main separately. Use an isolated worktree at the exact handoff SHA.
2. Run from that worktree's root with the system compiler and Python. Pick a fresh absolute `RUN` path under the existing durable engineering evidence directory. The script creates the last directory exclusively. No input downloads outside Git.
3. Save the original stdout, stderr, statuses and checksums. A nonzero process or partial output is a failure or incomplete qualification. Do not silently retry, loosen tolerances, suppress diagnostics or delete an earlier attempt.

```bash
set -euo pipefail
export LC_ALL=C CXX=g++
unset PYTHONOPTIMIZE
git fetch --no-tags origin main \
  investigation/intercept-retry-api-bridge-20261230 \
  investigation/intercept-retry-api-bridge-arm64-20261230 \
  investigation/intercept-retry-confirmation-arm64-20261230
for ref in 7f9e845780d1c9442822dccf1d1a2b0dedd38aab \
  0153fdb36ac2c8c96832b27be72aa8443acc64f5 \
  df0ee350768b489efc153a8e54ac32176a1e4c34 \
  f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93
do
  git cat-file -e "$ref^{commit}"
done
dir=benchmarks/engineering/composition_contracts_20261230
python3 -B "$dir/test_retries.py"
bash "$dir/qualify.sh" "$RUN"
(cd "$RUN" && sha256sum --check --quiet --strict SHA256SUMS)
cat "$RUN/status.tsv" "$RUN/verdict.txt"
```

## What to verify

- Only cases 141900100 and 141900201 are drawn from the archived extra fixture. Confirm training digests and compare to the ARM64 candidate lines from `df0ee350768b489efc153a8e54ac32176a1e4c34`. Require both successful profiled winners in each of original ASan/UBSan, revised ASan/UBSan and revised Release. Diagnostic drift is reportable, never silently normalized. RSS may vary.
- The script uses a separate 900 CPU-second and 1,200 elapsed-second limit per test process, with each archived input in its own child. These are engineering timeouts. They leave native fitting limits unchanged. ASan/UBSan runs with leak detection disabled. TSan is separate. Instrumented address-space reservations make a 512 MiB virtual-memory cap unsuitable here. Do not change host settings to force a sanitizer to run.
- Check original contracts against the revised header, multi-translation-unit linkage, budget boundaries, degenerate and nearly dependent inputs, underflow, cancellation within the profiled evaluation and overlapping solves. In the overlap, 141900100 must charge 854 loss attempts on the stopped side and 948 on the successful side. Inspect the partial native work disclosure and confirm that refusing a late reconstruction budget never leaks an earlier winner.
- Review whether the documented estimates and cooperative stop semantics faithfully match the implementation. Keep the two previous incomplete sanitizer cases separate from the new qualification result. A pass establishes focused compatibility only.

Publish sanitized records, checksums, a report and reproduction commands on a new isolated investigation branch. Include the exact tested source and production base, any incomplete checks, and direct links. Exclude binaries, private paths and unrelated work. Report the remote SHA and working-tree status. Stop at this engineering decision.
