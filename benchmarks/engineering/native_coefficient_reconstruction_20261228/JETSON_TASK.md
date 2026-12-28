# Jetson assignment for the native coefficient reconstruction prototype

Run a bounded ARM64 portability check and source review of this benchmark
in a separate worktree. Keep the production checkout, existing worktrees,
evidence and public API unchanged. Use ordinary user processes only. No
campaigns, sealed data, services or production PR. The protocol is fixed.
This is the same 240-case panel as the x86-64 study. It provides no further
independent statistical observations.

## Inputs and setup

Use the exact published results commit named in the handoff. Its parent
must be the pre-outcome source commit
`54c704f1097e51c169a3abf3c61776d7139f07db`, based directly on production
`64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`. Verify that the additions after
freeze are solely the report, assignment, comparator, evidence and checksums.
Fetch the prior benchmark with Git if necessary.

```bash
git fetch origin investigation/nonlinear-pooled-confirmation-20261228
git cat-file -e 'd917975eeb82be2e59c161a2e8cc929d34656e98^{commit}'
```

All files for this task are in
`benchmarks/engineering/native_coefficient_reconstruction_20261228`.
Read [the protocol](PROTOCOL.md), [the report](REPORT.md) and
[the reproduction steps](README.md). Check both checksum manifests and
replay the x86-64 offline audit using the commands in the report. Preserve
failures. Pick an unused durable output path before any fit. Record host,
compiler, flags, binaries and resource measurements. Use the existing
branch/worktree conventions and a separate results branch.

## Run once

1. Build the strict Release executables, run the linked contracts and
   the 24 Python tests, and run separate ASan/UBSan and TSan contract
   checks as feasible. Report any sanitizer limitations explicitly.
2. Run the archived 106000000-series comparison separately. The
   `native.py` command checks an x86-64 reference archive. Capture its
   exit code and JSON. If the sole differences are cross-host last-bit
   scores, quantify them and report the exact comparison as failed.
   A documented difference of that kind alone need not block the
   116000000-series portability replay. Stop on input drift, missing or
   corrupt artifacts, changed trees, different admissions or unexplained
   errors. Never weaken the same-host comparison.
3. Follow the README for one train, score, verify and offline audit sequence
   on 116000000–116000239. Run the scheduled fits exactly once. Never rerun
   an ID, fill a missing result, tune the policies, or replace a failure.
   Keep the output path outside tracked sources. Keep the trained decisions
   frozen before assessment. Save verification stdout separately. An
   incomplete schedule or audit is inconclusive. The protocol's per-stage
   and per-fit limits apply unchanged.
4. From the benchmark directory, after packing the new archive, run

   ```bash
   python3 -B compare_hosts.py evidence/records.json.gz "$out/records.json.gz"
   ```

   Report changed fields and IDs. Inspect the actual values for differences
   in training hashes, fits, work, trial lists, scores, decisions, selected
   expressions, identity classifications, numerical errors and bit counts.
   Verify the x86-64 reference expectation of 128 primary and 131 overall
   proofs separately from the native-versus-reference comparison on ARM64.
   Inspect 116000159, the admitted wrong-law control on x86-64, even if
   the selected incumbent is unchanged. Compare standalone CPU with A
   under the frozen 15% criterion. Keep child and stage costs separate.

## Review and publish

Check for correctness risks in the public API proposal. Prioritize missing
bounds on allocations that the scratch counter excludes, borrowed grammar
lifetime, interrupted work accounting, grammar compatibility, signed zeros,
loss underflow, ties and probes. Report what would need to change before
production. Do not edit the implementation or protocol during this replay.

Publish only sanitized results, measurements, cross-host comparison,
commands and checksums on a new investigation branch. Verify the remote
SHA. Do not push raw local paths or host-specific credentials. Report
outcomes and gaps even if the replay fails. No merge or PR.
