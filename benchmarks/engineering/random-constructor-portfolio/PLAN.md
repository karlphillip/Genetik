# Complementary search strategy experiment

## Base and scope

Base is `origin/main` at `1681af723dc1e411c340e3cf71c94bef47e5f08b`. Constructor and experiment code is recovered from the preserved `ce3cd3e7491181993f570617b6cc0be21d4af4a6` worktree. This is benchmark-only: no production algorithm, default, fitting policy, grammar, expression limit, or public API is changed. Every search uses `symbolicRegression()` and a deterministic per-search seed. Workloads use synthetic data, with training and test rows generated from different derived random streams. Test results are read after training-only model selection.

## Confirmatory questions and locked criteria

Primary comparison is a 17x ordinary-search process-CPU ceiling on independently generated mixed-interaction, nested-composition and log/radical train/test dataset pairs. Each configuration receives two paired search seeds for each of 20 independent datasets per family; dataset is the statistical unit. Fixed data seeds are shared across strategies within a pair. Search seeds for portfolio components are derived independently and reproducibly. Child searches run serially.

Configurations are A ordinary search; B reduced constructor (five-node feature ceiling, 25% pair sample, eight slots); C minimal correction (six-node ceiling, 25% pair sample, two slots); one development-selected conventional/constructive split; and its matched conventional two-search control. A portfolio splits total CPU, loss-attempt, generation and final-refinement allowances by the declared shares. Final-refinement reserve sums to 1,200 attempts, rather than 1,200 per child. Model selection uses only training MSE, then node count, then expression text. A post-hoc "either child recovered" count is labeled diagnostic and never reported as autonomous recovery.

Confirmation criteria fixed before reading confirmation outcomes:

1. The selected portfolio must improve mixed-interaction recovery over A, with a paired dataset-cluster exact sign-flip two-sided p-value < .05 and a paired 95% cluster bootstrap interval above zero. The bootstrap resamples datasets, keeping the two seed outcomes together.
2. The portfolio must retain at least 75% of B's incremental mixed recovery over A, computed on identical confirmation pairs as `(portfolio-A)/(B-A)` when `B>A`; if B does not exceed A, the constructive advantage failed to replicate and no retention claim is made.
3. On log/radical, polynomial, compound, transcendental and linear workloads, the candidate may lose at most 1 recovery per 40 paired searches to A; for non-near-zero baseline median test MSE it may not regress more than 10%. Near-zero cases report absolute deltas and are not ratio-tested. Median expression node count may rise by at most 20% and 3 nodes.
4. Across the three primary workloads, the candidate's aggregate recovery per process-CPU second must be at least A's. Exact paired tests use dataset-level means and Holm correction for the three primary workload comparisons. Numerical recovery means train and independent-test MSE <= `1e-4`, not symbolic equivalence.

These are engineering decision thresholds, not claims of formal scientific inference. No outcome-dependent tuning is allowed after fresh confirmation starts.

## Development policy

The preserved result is audited from its raw TSVs. The reduced constructor already has independent RNG state: feature/pair sampling uses a local `mt19937` seeded inside the provider, and does not advance the GA `RandomContext`. Its main coupling is that constructed expressions occupy initial slots; its CPU also consumes wall-clock allowance before evolution. The only minimal correction evaluated is restoring the six-node feature ceiling while retaining 25% pair sampling and reserving two of eight constructed slots for conventional initialization. Portfolio ratios D/E/F are 75/25, 50/50 and 25/75 conventional/constructive. A two-conventional-search control uses the same split and independent derived seeds. Portfolio constructor subsearches use the same reduced feature/pair settings with 70% of their own cap available to construction; the standalone A/B/C arms retain the original 30% setting.

Development settings are frozen: 17x is the primary budget; D (75% conventional/25% reduced constructive) is the single portfolio candidate, and `CTRL` is its matched 75/25 conventional two-search control. D was selected over E/F because all three had the same development mixed-interaction recovery (7/8), while D retained at least as many log/radical recoveries and gives more CPU to ordinary search. The development matrix used four independent datasets per primary workload and two paired search seeds per dataset; it is not confirmation evidence.

Development and confirmation use separate dataset/search seed ranges. A fresh confirmation result is never used to alter source or settings. The existing public API benchmark driver prints each component record and the training-selected portfolio result. All child CPU, startup overhead, training/fitting, initialization, evolution, refinement and selection CPU are accounted for. The process CPU cap is applied per component with total component caps summing to the configured overall budget.

## Reproducibility

See `README.md` for build and run commands. Strict floating-point Release flags are `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off`; no external solvers or additional dependencies are used.
