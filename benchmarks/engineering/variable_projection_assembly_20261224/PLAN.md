# Frozen Jetson variable-projection screen

## Scope and input freeze

This is a bounded offline re-fit of the four existing trajectories (two log/radical, two exponential-product), their 80 archived 46-offspring batches, and 128 training rows per batch. It performs no new search and creates no observations. Input bytes and upstream revisions are recorded in `SOURCE-SHA256SUMS` and the run manifest. Dataset family names and target equations are used only by the offline report; candidate pair selection and all fitting see the training rows, terms, and stored legal pair trials only.

The pair-audit implementation is pinned to `f6dc6556837778f75f5995bd000877cc3c153a17`; the preceding assembly implementation is pinned to `8cddc1b61d098633b77567df84776d54b3e51b23`. The exact four tasks are selected before refinement by minimum stored training MSE among the eight legal guided pair fits in each batch, then fewer nodes, then expression text. This freezes one pair per archived batch. No pair is re-ranked after refinement.

## Arms and bounds

All arms start from the same frozen materialized pair in each batch. Grammar/limits remain binary64 strict-FP, 31 nodes, depth 8, and absolute constants at most 2. Invalid, rank-deficient, low-pivot, out-of-bound, over-limit, or nonfinite candidates are rejected. Materialized candidates are rescored with `RegressionProblem`.

* **A — fixed pair:** no additional optimization. The already joint-QR-fitted expression is the batch result.
* **B — prior coordinate:** existing `fitConstants`, bounds `[-2,2]`, step `0.5`, minimum step `1e-8`, 4 sweeps, 64 proposals, maximum 128 objective loss attempts.
* **C — extended coordinate:** same existing coordinate implementation and bounds/steps, with 1,024 sweeps and 2,048 proposals, and the same 128 loss-attempt maximum. The proposal/sweep ceilings exceed what the loss cap can use on these inputs.
* **D — variable projection:** only constant nodes inside the two term argument trees are coordinate-proposed. For the initial state and every in-bound proposal, evaluate both terms, solve intercept and two outer weights with Genetik's bounded pivoted Householder solver, enforce the same pivot/coefficient/tree bounds, materialize, and use the public scorer. One initial projection/scoring counts as trial 1. Every subsequent proposed coordinate value counts as a trial, including out-of-bound, invalid-domain, rank, coefficient-bound, duplicate, or materialization failures. At most 128 total trials per batch, so D has at most 127 proposed inner-constant changes. No reference-informed starts are used.

D traverses inner constant slots in left-term then right-term postfix order. Each coordinate proposes `origin + step`, then `origin - step`, with the same coordinate-entry origin rule as Genetik. A strictly lower training MSE accepts a proposal. A sweep with no accepted candidate halves the step; stop below `1e-8` or at the trial ceiling. All step outcomes and QR work are retained.

## Accounting and selection

Compilation is excluded. Pair extraction/validation and the original pair QR used to freeze the common inputs are reported as shared preparation, not silently charged to one arm. Arm CPU includes its initial public score / baseline fit and all optimizer operations. D additionally reports QR solves, QR solver work units, term-row evaluations, and rejected proposals. Process CPU and elapsed measurements are collected around each arm; order rotates by batch to reduce order effects. No parallel execution is used.

Within each trajectory and arm, the winner is selected by training MSE, then node count, then exact exported expression text. Only after all winners are fixed are interpolation and extrapolation rows evaluated. The four original trajectories are the only statistical units; the 80 generations are not independent datasets. Raw per-batch and per-step outcomes are published. Equal-attempt reports use each arm's actual measured attempts (the 128 cap is not presumed to be consumed). The matched-CPU control replays D's recorded best-so-far trace at a per-batch CPU ceiling equal to C's measured extended-coordinate CPU for that same batch. This directly tests whether D can beat the stronger coordinate arm at equal refinement CPU; it is a trace-prefix outcome, not a second D execution. Shared frozen-pair preparation remains listed separately. A and B are reported at their actual lower CPU costs in the equal-attempt comparison. No assessment values affect either report.

## Stopping and corrections

Numerical replay, probes, refinement, and scoring are limited to 300 process-CPU seconds and 600 elapsed seconds total. Compilation is separate. Stop at either cap and keep partial records. Before interpreting arm results, independently recount joint training/interpolation thresholds from the prior `FINAL` records as `max(train_mse, interpolation_mse) <= threshold`; equality passes, both splits must pass, and invalid/nonfinite/missing data do not pass. This corrects the earlier narrative that counted some records at `1e-8` despite errors above it.

Numerical thresholds are approximation metrics, not mathematical equation recovery. Existing interval counterexamples are retained for the prior candidates. New finalists are passed to the same witness checker where its supported grammar permits; unresolved is not equivalent. Real-function statements remain separate from strict binary64 scoring.
