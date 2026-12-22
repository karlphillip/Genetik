# Jetson assignment for the compact polynomial constructor

## Objective

Determine whether a small quadratic feature library improves equation discovery through Genetik's public `symbolicRegression()` API under fixed total CPU budgets. Use unprivileged, synthetic engineering benchmarks. Preserve the existing worktrees, untracked data, historical evidence and the local dimension-aware experiment at `a18283de`. Leave that negative result unpublished. Skip additional services, governance changes and formal campaigns.

## Reproduce the reference

Use the exact commit given in the handoff prompt in an isolated worktree. The reference source base is PR #142 merge `af87452c95fe24a72ca93553be9a0dd29b75bac8`. Follow the repository's branch lifecycle. Keep the published reference branch unchanged. If main has advanced, record it and use a separate branch from fetched main for new engineering work.

Read README.md, inspect the source and verify the checksums. Run the following from the reference worktree root, supplying your own existing evidence directory as the optional final argument for persistent results.

```bash
bash benchmarks/engineering/compact_constructor_probe_20261222/replay.sh
```

Reproduce the 36 constructor cases and 84 coverage cases. Independently check the polynomial terms and exact coefficients. Diagnose the 14 reference coefficient mismatches, including row arithmetic, numerical conditioning, coefficient rounding and evaluation order. Distinguish exact real-polynomial equality under binary64 literals from bitwise execution. Record differences across ARM64 and x86-64 without forcing agreement. Preserve the original records and new results separately.

## Test generalization

Prototype an opt-in initializer using all input variables, their squares and unique pairwise products. Reuse existing Genetik numerical and expression machinery. Retain the three-term beam as a control and assess whether bounded sparse regression merits further work. Keep targets and held-out data unavailable to the constructor. Avoid assumptions about the active variables or true terms.

Use new datasets for 2, 3, 5 and 8 variables, one to six active terms, coefficients of either sign, irrelevant and correlated inputs, varied scaling, and noiseless and noisy observations. Include out-of-class targets. Use linear, rational, transcendental, nested and log/radical workloads as guardrails. Include structural and numerical checks for rank-deficient or poorly conditioned fits.

## Public API comparison

Use the same final-refinement policy and paired inputs and seeds in all arms.

- A uses ordinary search.
- B adds the released constructive initializer.
- C uses the compact polynomial initializer.
- D shares initialization slots and resource allowances between the compact and released constructors.
- E uses a matched-cost random-feature control. Specify which degrees of freedom are randomized and verify actual cost.

Apply 3- and 10-second total process-CPU targets, including construction, fitting, evolution and refinement. Record overhead and overshoots. Keep the existing 64 MiB workspace, 100 million work units and all expression, slot, enumeration and pair limits across the whole initializer. Verify actual live allocation and complete work accounting. The reference compact probe has only partial accounting.

Report per-seed support recovery, exact identity where decidable, counterexamples, joint numerical recovery at 1e-4, 1e-6, 1e-8 and 1e-12, extrapolation error and invalids, complexity, initialization CPU, peak live allocations, search throughput and recoveries per CPU-second. Retain raw candidates, prepared generation zero and enough lineage to attribute final results. Separate numerical fits from equation discovery, and noisy prediction from noiseless recovery.

## Decision and handoff

Start with a small feasibility screen. Freeze the candidate, acceptance criteria and matched controls before fresh confirmation. Require meaningful recovery gains under matched CPU, low overhead, strong polynomial support recovery and no material regression on previously successful families. Keep defaults unchanged. Verify deterministic behavior, failure handling, concurrency, strict floating point and public API compatibility.

Resolve routine problems autonomously. Obtain an independent review of any candidate recommended for integration. If qualification fails, preserve the local experiment and identify the main limiting mechanism. If it passes, report the qualified candidate, tests, evidence, limitations and proposed PR scope for Karl's approval. Leave main and the reference branch unchanged.
