# Jetson portability check

Use this published investigation branch in an isolated worktree. Preserve main,
the existing evidence checkout, earlier IDs, and all old results. This is a
synthetic engineering replay only. No PR, production edits, formal campaigns,
external solvers, sealed rows, service installation or privilege changes.

1. Check the two manifests and reproduce evidence/audit.json as described
   in REPORT.md. Read the protocol correction and the separate control.
2. Run the README build, 20 tests and the 240-ID schedule once on ARM64.
   Run the separate control/README.md schedule once as well. Keep outputs
   in fresh directories under the existing Genetik-data root. The schedules
   have 240 and 48 IDs respectively. No new IDs, retries or replacements.
   Never invoke the original runner from ca5a936.
3. Observe the documented per-stage limits and six CPU seconds per solve.
   Report cumulative process and child CPU and elapsed times separately.
   Preserve any failed record and report incomplete coverage as inconclusive.
4. Compare the ARM results to each corresponding x86 ID. Distinguish changed
   training inputs, status, selected expressions, canonical proofs, bitwise
   counts, split losses and controller-inclusive CPU. Keep results separate
   across machines. The pooled R+D comparison is exploratory. Recount it
   from the stored candidate scores without fitting again.
5. Publish sanitized results and reproduction commands to a new investigation
   branch, leaving this branch unchanged. Report the exact commit, limitations
   and recommendation. Do not treat either panel as general solver evidence.
