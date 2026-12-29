# ARM64 portability check for adaptive retries

Fetch the handoff's exact SHA from GitHub into a fresh isolated worktree.
Use the published investigation checkout with its evidence, including the
little-endian binary64 target columns. The implementation and panel design
are pinned at `c13f61006a3472c1c5dad62bf2366f11fc0556bb`, production
base `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.

1. Review PLAN.md, REPORT.md, and README.md. Check the original frozen
   implementation against the final evidence commit. Verify SHA256SUMS
   and the offline audit, including the separate recount. Inspect the
   actual local and global fitting budgets, retained intercept handling
   and order of candidates. Where locally available, use both prior
   checkouts to run check_controls.py as described in README.md.
2. Build strict Release. Run the native contracts, 12 disposable IDs,
   harness, witness and account tests, the real 384-call disposable cap
   comparison, public API contracts, and focused ASan/UBSan smoke.
   Record any limitations including platform-specific work drift.
3. If the offline audit and Release checks pass, run the exact portable
   schedule **once** following README.md. It already includes all 17
   historical partial-budget cases and the displacement incident.
   Do not run these inputs separately, select a new panel or retry
   failed IDs. Use one process at a time. Preserve failures and raw logs.
   The complete runner through scoring has 800 process CPU and 1,200
   elapsed seconds. Each native child has 3 CPU seconds, 10 elapsed
   seconds and 512 MiB address space. B plus any one alternative must
   fit six CPU seconds. Keep builds, disposable checks and offline
   analysis separate.
4. Verify the per-case comparisons, intervals or counterexamples, all
   score records and actual budget charges. Check cases 131900332,
   131900430, 131900440, 131901113 and 133900028 explicitly. Compare
   G and J full-budget trials, partial-grant sizes, remaining attempts,
   stopping reasons and any identity losses against F. Check V and W
   separately. Report proof decisions under the original restricted
   criterion, with expanded exponentials only as a supplement. Distinguish
   differing diagnostics from differing decisions.
5. Publish sanitized results and reproduction commands with environment,
   resource totals, caveats, archive hashes and final SHA on a separate
   investigation branch. Preserve existing worktrees and evidence.
   This is a same-input portability check. No parameter tuning, new
   data, private inputs, competitive campaign, production change,
   PR, merge, or privileged infrastructure.
