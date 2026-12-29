# Replicate the fixed comparison on ARM64

Use the exact published investigation SHA supplied in the handoff, in an
isolated worktree from GitHub. All inputs are in this branch. The panel was
fixed in `e4b65599f4e7a60c6cc6f065929bcf6502435f68` on production
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. Read the plan and the
report, check scope, and follow [the reproduction guide](README.md).
Keep the existing worktrees, archives, production source and defaults intact.

1. Verify the checksum manifest, regenerate the per-case analysis offline
   and check all published comparisons. Run the existing witness suite,
   Release build and disposable checks, including tests for altered intercepts
   and changed winners. If available, use SymPy to cross-check the proofs.
   Keep the fixed restricted test separate from any additional identities.
2. On the Jetson, run the **portable** 272-case synthetic public-API
   comparison once. Do not regenerate reference labels with the host math
   library. Use one process at a time, the specified strict floating-point
   flags and the original seed order. For the panel keep the 600 CPU-second
   and 960 elapsed-second totals, 512 MiB child address-space bound, 3 CPU
   and 10 elapsed seconds per child and 6 CPU seconds per policy including
   the shared baseline. Never retry a failed scheduled record or replace a
   refusal. If incomplete, preserve the partial log, failure and charges.
3. Compare every training and assessment binding, route, shortlist, start,
   winning expression, proof, numerical classification, work and score.
   Verify H uses exactly the T and Z trial subsets specified in the plan.
   Check the diagnostic on capped fits, real-offset controls and dropped
   ranks using saved records. Distinguish any intermediate rounding or timing
   change from a changed decision. Report maximum CPU, elapsed and RSS,
   all exclusions, and any change to the fixed acceptance decisions.
4. Publish sanitized results and reproduction commands on a new investigation
   branch, with a fresh checksum manifest and exact SHA. This is a portability
   replay. Do not pool it as new observations, change algorithms, tune caps,
   run extra datasets, access sealed data, open a PR or merge.
