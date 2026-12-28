# Jetson assignment for separate authorization

## Question

Can a bounded, training-only adjustment of fitted literals recover the exact real equation more often on clean simple-coefficient laws, without making credible near-grid and arbitrary-coefficient fits worse? Test this as an optional postprocessor, with no change to the installed library, PR or merge.

First reproduce the archived review using README.md. Independently validate the arithmetic, counterexamples and selected coefficients, including 71850006. Report any host differences. Stop on input drift or unresolved verification failures. No changes to the archive. The following prospective phase is separate and requires explicit authorization.

## Prospective engineering screen

Use the merged Genetik revision 64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8 and strict optimized C++20 scalar evaluation, with 128 rows, expression limits {31,8,2}, native MSE, default nonlinear-pair tolerances and the full dictionary output operator set. No fallback or automatic solver changes. Freeze all IDs, control code, scoring and interpretation in a local commit before inspecting fresh outcomes. Have a separate read-only review check for target leakage, domain handling, literal roundtripping and accounting.

Use exactly 240 new independent datasets. Cross the six archived families log_radical, exp_product, sin_product, cos_product, exp_sum and nested with five coefficient regimes and eight fresh independent seeds per cell. Keep the two fixed shifts at 1.1 and 1.2 and omit any unused coefficient. Preserve the pinned fixture formulas, dimension permutations and training, interpolation and outside-box sampling policies. Use fresh public synthetic data only. Use separate random streams for coefficients, sampling and negative controls. Publish the exact seeds and byte-level generator recipe.

1. Dyadic grid. Sample each free coefficient uniformly from 5/16 through 14/16 in steps of 1/16.
2. Simple fractions. Sample uniformly from distinct reduced fractions in [0.3,0.9] with denominator 3 through 31 excluding powers of two.
3. Decimal grid. Sample integer hundredths 31 through 89 uniformly.
4. Continuous. Use the archived generator's uniform binary64 distribution in [0.3,0.9].
5. Near-grid negative control. Draw from the dyadic grid and perturb one independently selected free coefficient by randomly signed 1e-10 before generating the data.

Use the actual binary64 coefficient serialized with round-trip precision as the target in every regime. For example, the simple-fraction regime means the double nearest to the fraction, never the unrounded rational. Treat coefficient regimes as hidden from the solver and all selection logic. No noisy arm in this screen.

## Arm contract

Run fitNonlinearPair once per dataset, then fork the frozen result for four deterministic policies. Every arm receives the same underlying expression, rows, grammar and limits. A refusal is retained as a miss for every arm. Record all decisions before exposing any law text, seeds, family labels or additional samples to the scorer.

* A returns the unchanged API result.
* Z uses proposals(expression, 'offset') to round near-zero literals and remove neutral additive constants.
* R uses proposals(expression, 'simple') for nearest bounded-denominator coefficients.
* D uses proposals(expression, 'decimal') to round to hundredths.

Use proposals.py unchanged. At most four alternative expressions per policy. Generate in the supplied fixed order. No fitting, adaptive threshold adjustment or replacement based on test data. Evaluate using ordinary Genetik parsing and binary64 arithmetic. Reapply grammar, limits, finite probes and default relative residual threshold. Reject any proposal with a nonfinite prediction, invalid domain probe or failed training admission. Among the original and admissible proposals choose the lowest training L2 error using iterative hypot. On exact ties keep the original, otherwise choose the earliest proposal. Retain all candidates, work and errors. The simpler policy can miss a generating expression whose evaluation order rounds differently. Diagnose those misses without changing the rule.

## Endpoints

After freezing every choice, independently score all 240 scheduled cases per arm, including abstentions. Report counts for generated candidates, admitted proposals, selected changes, true positives, losses and errors at each stage. The primary metric is exact real-expression equality under the restricted canonical rules on the 96 dyadic and simple-fraction cases. Count only complete key equality, including biases. Validate each positive independently, reject contradictory witnesses and fail closed on unsupported or ambiguous forms. A key mismatch is unresolved unless the pinned interval checker supplies a counterexample. Absence of a counterexample never proves equality. Report exact rational algebra separately from bitwise equality on training rows. Require negative controls covering a one-step coefficient change, a missing term, a wrong product argument and a shift inside a partial function.

Secondary endpoints include the three-split 1e-24 and 1e-12 numerical hits, boundary validity, outside-box MSE, expression size and CPU. Report aggregate time spent in the shared base call once, incremental per-arm costs and the standalone base-plus-policy CPU for each arm. Report independent regime and family tables including denominators. Do not extrapolate to general symbolic regression or claim the generating formula is uniquely identified.

## Decision and cost

Advance R only to further testing if its exact count beats both A and Z by at least 16 paired net wins each on the 96 primary cases, each two-sided exact McNemar test passes Holm adjustment at 0.05, and no existing proved A identity is lost anywhere. Require zero new invalid selected predictions, zero lost baseline strict hits across the 240 cases and no greater than 15% aggregate standalone CPU overhead versus A. Report D as a descriptive competing prior in every regime. Also report losses versus D and any continuous or near-grid case in which a selected change increases outside-box MSE. Failure or incomplete evidence means no integration recommendation.

Use the overall limits in the authorizing message. Cap each solver call at six process CPU seconds. Do not repeat scheduled IDs, reuse earlier failed trials or replace failures. If the remaining allowance cannot support a complete result, preserve the original schedule and stop with the partial counts marked inconclusive. Use ordinary CLI tools. Publish only the sanitized investigation branch, checksums, frozen decision, code, tests, model outputs, resource totals and per-ID evidence. No production edits or automated services.
