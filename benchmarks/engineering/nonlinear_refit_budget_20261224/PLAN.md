# Frozen fresh development screen

This plan is frozen before generating any fresh trajectory or scoring fresh candidates. Archived replay was completed first on the Jetson and passed the task gate.

## Inputs and split

- Families: the two original families only: `log_radical` (2 variables) and `exp_product3` (3 variables).
- Fresh data/search seeds: log/radical `2026127201` through `2026127220`; exponential product `2026128201` through `2026128220` (20 independent deterministic parameter/data seeds per family; all disjoint from archived seeds).
- Existing source law and row generator are pinned to commits `fec7d48342e081314035a360cc64a17eaf7210b6` and `8d87eda0c5a0c77c2ee8347f843b9702f11a2001`. Each seed independently derives coefficients and three data streams by the existing `seed+0x10000`, `seed+0x20000`, and `seed+0x30000` scheme.
- Training: 128 rows, original family-specific box/distribution. Interpolation assessment: 256 new rows in original box. Wider-range assessment: 256 new rows on the existing widened range; this overlaps training. Outside-box error will also be calculated on just the wider-range rows with at least one coordinate outside the training box. No assessment values may be read by construction, coefficient fitting, or winner selection.
- Strict FP, serial execution, one reproducible seed per trajectory. Search configuration and 20-generation baseline trace recipe are unchanged. Retain all eight highest training-ranked pair trials per generation, with explicit invalid/missing slots; no replenishment.

## Pair construction and common input pool

For each of 20 committed generations, process the fixed proposal trace with the archived term-assembly code and training rows. Exact duplicate and invalid-feature handling, single-feature fitting, baseline-MSE-reduction/node/key ordering (including the original floating-point subtraction and tie behavior), and top-32 cutoff follow the pinned assembly implementation. Rank all unordered pairs in that top-32 pool by centered two-column least-squares training SSE reduction. The coarse projection is used only for ordering; ties use rounded-to-14-decimal projected MSE then original feature ranks. Fully fit each of the top eight via the existing bounded pivoted Householder QR, require finite coefficients within ±2, and materialize/check/score the ordinary expression. Store all eight positions and explicit invalid status if any position fails. All refit arms receive the same immutable pair pool.

## Refit arms

Per dataset trajectory, choose only by the training score, then node count, expression text, generation and rank:

- A: best unrefined candidate.
- B20: prior coordinate fitting, up to 20 fits, 4 sweeps/64 proposals, 128 loss attempts per fit.
- C20: stronger coordinate fitting, up to 20 fits, 1024 sweeps/2048 proposals, 128 attempts per fit.
- LM20: full Levenberg–Marquardt, up to 20 fits, same 128 attempts per fit.
- S1: selective LM on the best candidate (affine coefficients plus first postfix literal in each term).
- S2scale: selective LM on the two best candidates, insert multiplier 1 for literal-free terms, same slots/caps.
- Sdiv: selective LM on best and first different unordered unary-root signature, no scale insertion.
- LMdivScale: full LM on best and first different signature, with scale insertion.
- SdivScale: selective LM on best and first different signature, with scale insertion.
- SrandDivScale: matched two-fit control: retain the best candidate and choose the second uniformly from remaining eligible different-signature entries using a separate fixed RNG stream; same selected constant slots, scale insertion, two fits, limits and settings as SdivScale.

Every attempt, scan, expression modification, check, verification score, and winner update is charged. Full fixed-work results are retained. The per-trajectory equal refinement CPU ceiling is fixed at 91.8385 ms, the median C20 per-trajectory CPU measured over the four archived cases (rotation median). A fit is not started after the current process CPU exceeds the ceiling; a fit already in progress is completed and any overshoot is reported. The same rule applies to every arm. Equal-CPU comparisons use completed-fit prefixes, not hidden extra work.

## Scoring and decision rules

Primary numerical outcome is joint training and interpolation MSE at `<=1e-8` and `<=1e-12`; report all counts and per-seed rows. Wider-range and outside-box MSE are separate. Missing/invalid retained trials stay in denominators. Selection is training-only. Final scores are computed after the selected expressions are frozen.

The confirmation threshold from the task is at least four net additional joint `1e-12` hits out of 40 against both S1 and SrandDivScale at equal refinement CPU, no family net loss against either, no >10% per-family median wider-range MSE deterioration (floor `1e-12`), and no budget breach. This is exploratory development evidence, not a significance claim.

## Numerical ceiling

One top-level supervisor limits all replay plus fresh numerical processes to 600 process-CPU seconds and 1,200 elapsed seconds (excluding compilation). No retries/replenishment. Each child is bounded. Actual CPU/wall usage and incomplete rows will be preserved.
