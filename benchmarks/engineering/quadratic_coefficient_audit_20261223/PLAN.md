# Frozen direct-quadratic qualification plan

This plan is committed before the fresh dataset generator is run. It is an ordinary synthetic engineering qualification, not a claim about unconstrained symbolic regression.

## Compared methods

- **Q:** the previous support proposal followed by a separate retained-support least-squares refit, reconstructed from the pinned public screen implementation.
- **F:** corrected two-solve fitter from `quadratic_public_probe_20261223` with shared-factor construction disabled. This is the primary proposed direct fitting method.
- **F-factor:** the same corrected fitter with the published one-shared-pair factoring path enabled; this is an ablation, not the primary design.

All arms use one identical training dataset per case, the same fixed quadratic feature family, Genetik's stable Householder least-squares implementation, expression limits `{31 nodes, depth 6, |constant| <= 2}`, and no coefficient perturbation. Training observations alone drive support selection, coefficient fitting, legality decisions and choice. Each returned expression is rescored through `RegressionProblem::measure` and the expression evaluator. Held-out observations are generated independently and are opened only after fitting and selection.

## Fresh data schedule

Generate exactly 240 datasets from a committed deterministic schedule: 160 representable, well-conditioned quadratic cases and 80 challenging or negative controls. Dimensions in positive cases cycle from 1 through 8; term count, intercept presence, coefficient class (integer, dyadic, decimal, or general binary64), signs, input scale and train/interpolation/extrapolation seeds vary. Positive target expressions are checked against the grammar and limits before fitting. Negative controls cover collinearity, duplicated sites, rank deficiency, underdetermination, noisy and perturbed targets, nonquadratic targets, near-constant responses, out-of-bound coefficients and unsupported objectives. Excluded/unsupported target controls remain in the denominator of the negative-control report and are not mislabeled as fitter failures.

Every case gets 128 training rows unless a deliberately underdetermined control specifies fewer. Each case has an independent 128-row interpolation set and 128-row disjoint extrapolation set, with target-domain checks recorded. At most three direct variants run per dataset. The overall fresh measurement process CPU budget is 900 seconds, inclusive of data generation, fitting, expression rescoring, exact-polynomial classification and output. It stops before starting another dataset if the remaining budget cannot complete all three variants; incomplete cases remain explicitly marked.

## Coverage correction before confirmation

The first 240-case run is retained as a development pilot, not confirmation: a source-coverage audit after the run showed that it exercised 31-node/depth-6 limits indirectly but did not deliberately include enough near-boundary positive targets. The pilot outcome values did not guide the correction. The frozen confirmation generator design designates 20 positive cases (the first 20 cases with dimension >= 3) with five distinct quadratic terms and no intercept. Their target tree has 29 nodes and depth 6; each is checked against the unchanged `{31,6,2}` limits. This directly covers the requested near-node/depth boundary. The confirmation schedule uses new, disjoint seed namespaces: positive seeds start at `0x7F3A5C91`, challenge seeds at `0xD4E12A77`, retaining the same independent split-seed derivation and family composition. The prior pilot's seeds and results remain published separately and are not pooled with confirmation.

## Frozen measurements and acceptance

Report complete denominators, method dispositions, support accuracy, exact real-polynomial identity, coefficient ULP distances, normalized train/interpolation/extrapolation MSE, invalid predictions, work units, latency, peak live C++ allocation and process RSS. Numerical approximation and exact polynomial identity are separate outcomes. Dataset is the unit for paired comparisons; use paired differences and exact McNemar tests for binary outcomes, with confidence intervals reported even for small counts.

For well-conditioned representable cases, feasibility requires at least 95% accepted with correct support and joint normalized MSE <= 1e-12 on training, interpolation and extrapolation; no more than a five percentage-point net exact-identity loss relative to Q; median end-to-end direct fit plus public scoring below 250 ms on this Jetson; deterministic replay; explicit declines for out-of-scope objectives; and zero work or memory-limit breaches. Declines count as misses. Report subgroup regressions and uncertainty even if point criteria pass. A failure is an acceptable result.

No evolutionary searches, test-guided selection, coefficient nudging, automatic family inference, production API edits, or changes to released defaults are part of this qualification.
