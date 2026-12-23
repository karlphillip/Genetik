# Jetson assignment — test whether fitting the retained polynomial terms improves equation discovery

Use the repository's ordinary synthetic engineering workflow. Keep this audit and the original evidence branch immutable. Work in a new isolated worktree from fetched main. Record the base and check compatibility with af87452c95fe24a72ca93553be9a0dd29b75bac8. Preserve all earlier work. No production changes, sealed data, competitive campaigns, services or privileged operations. No PR or merge.

## Reproduce first

Follow REPORT.md in this directory to fetch and verify the evidence at 85fa540069680c27e5e220ecbd2e1d0cd8cd7d52 and replay the audit on the Jetson. Investigate discrepancies, especially in coefficient rounding, and preserve the original numbers. Check the B/C dispatch, termination behavior, and poly5_interactions counts. Do not spend a confirmation budget on the prior driver.

## One comparison

On the same 14 development workloads and five paired datasets from development_10s.tsv, compare four arms. The objective is strict recovery of equations, with a conservative fallback on functions outside the basis.

- B runs the released provider and evolution with final refinement.
- P repeats the signed-unit polynomial insertion from the previous screen with the same corrected stopping behavior.
- Q runs B unchanged and separately forms P's training-selected polynomial support with its own local state. Solve once more on just those retained terms and use the actual fitted coefficients within the existing limits. No extra free parameters. Keep B unless the legal candidate strictly improves B's training MSE and has training MSE at most 1e-12. This absolute cutoff is a diagnostic on this suite only.
- R uses the same independent fit and selection rule as Q on the previous random-basis support, with identical feature count, proposal count, solver, row access, limits and scoring policy. Record differences in retained term counts, work and CPU. Decline rank failures and out-of-bounds coefficients without clipping.

No Q/R insertion, ordinary draw offsets, extra evolutionary searches, test-based decisions or tuning. Do not use knowledge of the target family, coefficients or support to form candidates. The audit code extracts terms from archived records only for replay. In the new comparison derive them from training data on every call. Include a small fixed-work check that Q and R preserve B's raw population, generational outcomes, work and full RNG state before the final choice. Compare the chosen supports with the archived last P/R proposals.

Use serial optimized strict FP and one combined 10 process-CPU-second allowance per arm, including construction, both fitting stages, selection and scoring needed for the decision. Charge provider, feature, QR and evaluation work within the existing combined limits, including 64 MiB workspace, 100 million initializer units and 600,000 loss attempts with the same 1,200 final reserve. Check remaining resources before doing additional work. Decline if unavailable. Record overruns, failures and fallback costs. Rotate arm order. At most 280 timed development searches. No fresh confirmation in this assignment.

Before starting the matrix, test a real public-API time stop. A true snapshot return means cancellation and skips final refinement. Use the earlier phase-limit approach or another supported budget stop that leaves refinement eligible. Verify positive refinement work on an eligible nonzero incumbent, exact-fit skipping, and genuine cancellation separately. Log stop reasons, evolutionary incumbent and refined expression, proposal before and after refitting, final choice, counters and timing. If a probe fails, fix the harness before the timed runs. Keep held-out scoring separate until selections are locked.

## Decision

Report exact real-polynomial identities on all 35 polynomial cases, separately for 30 quadratic-family and five cubic cases. Distinguish missing support from coefficient differences. Report joint 1e-4, 1e-6 and 1e-12 counts, wider-domain error, paired wins and losses, per-family medians, nodes, CPU and peak workspace. Identify how much of the apparent gain is explained by restored final refinement alone. Report any cases in which Q or R replaces an exact or better-generalizing B expression. Retain the historical wider-domain split for comparison and distinguish its overlap with the training range.

Recommend fresh confirmation only if Q exceeds both B and R on exact identities and joint 1e-12 counts, preserves every family's B joint 1e-4 count, and avoids a greater than 10% rise in median nodes or per-family median interpolation or wider-domain MSE versus B. For this development decision use 1e-12 as the floor for each error median before taking ratios. Treat these as proposed screening criteria. Do not relax them after seeing outcomes.

Publish the sanitized report, reproducible code and per-run evidence on a dedicated investigation branch even for a negative result. Return the URL, exact commit and decision. Keep private paths, binaries and unrelated data out of Git.
