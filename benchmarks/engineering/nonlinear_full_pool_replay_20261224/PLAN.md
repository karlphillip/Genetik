# Frozen fresh confirmation plan

This plan is committed before generating any fresh dataset. It preserves the
task's six arm/policy definitions and does not change Genetik production code.

## Question and primary comparison

Does cached, full eligible-term pair ranking improve joint training and
interpolation MSE recovery at `<= 1e-12` over cached top-32 ranking when the
same ordinary evolutionary trajectory, pair-slot count, fitting rules and
per-trajectory process-CPU ceiling are used?

Primary arms are full eligible pool `SdivScale` and top-32 `SdivScale`. The
only difference is whether ranked individual terms are cut to 32 before pair
generation. Both use the cached binary64 projection scorer. Each dataset has
one ordinary, no-final-refinement, 20-generation baseline trace. The same trace
and training rows feed both arms. Each generation has exactly eight ranked
pair slots. Invalid or missing slots are retained as failures and are never
replenished.

Secondary, exploratory full-pool policies are `S1`, `S2scale`, `Sdiv`,
`LMdivScale`, and `SrandDivScale`. The ordinary-search result and unrefined
best pair are context only. They do not replace the primary paired comparison.

## Settings frozen before data generation

- 40 independent datasets for each of `log_radical` and `exp_product3`.
- Dataset/search IDs: log/radical `2026129401..2026129440`; exponential
  product `2026129501..2026129540`. These do not overlap the archived
  `20261272xx` or `20261282xx` IDs. The target-law stream uses the ID xor
  `0x9e3779b97f4a7c15`; train/interpolation/wider row streams use ID offsets
  `0x10000`, `0x20000`, and `0x30000`, respectively. Random-diverse selection
  uses ID xor `0xD1B54A32D192ED03`.
- Coefficients are independently drawn from the archived uniform `[0.3, 0.9]`
  distribution. Grammar is Add, Subtract, Multiply, Divide, Sin, Cos, Exp,
  Log and Sqrt. Expression limits are 31 nodes and depth 8; constants are
  bounded to `[-2, 2]`.
- 128 training and 256 interpolation rows per dataset. Training and
  interpolation inputs use the archived three-mode deterministic sampler,
  bounded to `[0.15, 1.6]` in both log/radical dimensions and `[-0.8, 0.8]`
  in all exponential-product dimensions.
- 256 wider assessment rows are independently sampled from `[0.02, 2.5]`
  (log/radical) and `[-1.44, 1.44]` (exponential product), with rejection
  until every retained row has at least one coordinate outside the training
  box. These rows are not loaded or generated in the trace, term ranking,
  fitting or training-only model-selection process.
- Each generation extracts terms from the same 46 ordinary offspring,
  evaluates the same existing feature family, preserves duplicate handling,
  ranks pairs by the cached projection, and emits eight slots. No target,
  test rows or family-specific candidate filters are used for selection.
- Pair fitting is the archived bounded pivoted Householder QR followed by
  ordinary checked expression evaluation and the archived `fitConstants`
  policies. Each fit is capped at 128 training-loss attempts. Expression
  limits and coefficient bounds remain unchanged.
- The equal-budget ceiling is 6.0 process-CPU seconds per complete arm and
  dataset, including shared trajectory, feature generation, cached ranking,
  fitting, training-only selection and independent verification. This ceiling
  is set before fresh data: the archived cached full-pool maximum screening
  cost was 4.499151 seconds per dataset; adding 25% gives 5.624 seconds, and
  6.0 seconds leaves a small allowance for the archived trajectory and
  verification. A run crossing the ceiling is recorded as a failure and is
  not rerun. Actual CPU and elapsed totals are reported; unused budget is not
  presented as consumed compute.
- Full-work outcomes use the same fixed 20 generations, eight slots per
  generation and 128-attempt fit cap. Paired arms use identical datasets,
  traces, and selection rules. Fresh arm order alternates by dataset ID.

## Endpoints and acceptance criteria

Primary endpoint: joint training and interpolation MSE `<= 1e-12`.
Extrapolation uses the separate 256-row conditioned wider set. Threshold
recovery is numerical evidence only, not a proof of equation identity.

The full-pool arm passes only if all of the following hold:

1. At least 12 net additional primary hits among 80 paired datasets.
2. Two-sided exact paired discordant-outcome test `p < 0.05`.
3. No net loss in either 40-dataset family.
4. No increase per family in invalid interpolation or invalid wider
   predictions.
5. Median wider assessment MSE is no more than 10% worse per family, with a
   `1e-12` denominator floor.
6. No per-run 6.0 CPU-second budget breach.

Report paired confidence intervals/effect sizes, all secondary arms,
per-family outcomes, fit work, expression size, peak memory, missing/invalid
slots, and mathematical witness dispositions. Apply the interval witness
checker and family-specific incorrect-law controls. Proved, disproved and
unresolved mathematics remain distinct from binary64 evaluation.

## Confirmation exclusion and analysis

All previous archive, prior exploration and development IDs are excluded.
No settings change is allowed after generating any fresh row or observing a
fresh outcome. Any error correction that changes candidate eligibility or
output invalidates this screen and requires new confirmation IDs; otherwise
the screen is reported as exploratory. No fresh holdout is used to tune a
candidate, policy or setting.
