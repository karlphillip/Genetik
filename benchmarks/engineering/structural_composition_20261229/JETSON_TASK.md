# ARM64 portability check

Use the exact published investigation SHA from the handoff. Fetch it
directly from GitHub and make a separate clean checkout. The first
investigation commit is `c9f0ab11bcad75e490ecf3e6579c866cda9f2bcf`,
directly based on `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
Keep the primary checkout, older worktrees and evidence unchanged.

1. Audit the scope, read PLAN.md and REPORT.md, and follow README.md
   through the offline replay, build and disposable checks. Use strict
   FP, GCC, a single process at a time and the existing interval checker.
   Run the additional SymPy check if available. Preserve and explain the
   distinction between seven and eight identities for R.
2. Run the fixed panel once using the portable mode. Keep 420 CPU and
   720 elapsed seconds for the panel, 512 MiB per child, 3 CPU seconds
   per fit process, 6 per policy including B and 10 elapsed per child.
   Check the execution environment first. Never retry a failed panel ID.
   Preserve failures or incomplete results. Do not create additional ID
   ranges, tune the policy or run competitive or sealed datasets.
3. Check all 128 training and assessment bindings. Compare against x86-64
   at shortlist, fitting slot, selected expression, numerical, identity
   and CPU levels. Report any prediction or score changes separately from
   changes to identities. Verify the eight T-over-A wins, the initial
   ranks and the 15 compatible capped misses. Investigate discrepancies
   from records alone. Keep the two host replays statistically paired.
4. Review the grammar scope, admission and counterexample handling,
   fitting budget, paired tests and support diagnostic. Confirm that no
   target information enters selection. Retain the qualification limits.
5. Publish sanitized host results, reproducible commands, checksums and
   the comparison on a new investigation branch. Report the exact SHA.
   Do not change production code, open a PR or merge.
