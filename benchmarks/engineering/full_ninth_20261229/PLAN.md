# Live conditional ninth start

An isolated engineering comparison of Genetik's public fitting functions
on noiseless synthetic data. Base 7f9e845780d1c9442822dccf1d1a2b0dedd38aab.
Keep the library, application defaults, model dictionary, scoring rules,
existing investigations and released limits unchanged. All new limits
apply only to this experimental harness.

## Hypothesis

A full ninth fit can retain all eight useful starts and recover equations
which the previous adaptive cap missed. Can the first eligible pair beat
a random eligible pair with the same allowance? Does the incremental
work buy more proof recoveries than the existing adaptive cap?

## Fixed design

Each training case contains 128 rows of three variables. Run B, the released
nonlinear pair fitter with coefficient reconstruction. Only a residual refusal
routes to the extended policies. Preserve other B decisions. The native
process receives only training rows, policy letter and a draw in [0,60).
All extended policies independently rank 52,992 bases and fit the same
two single terms followed by six pairs with intercept, up to 128 LM loss
attempts each. Reconstruct coefficients on each result and select the
admitted model with minimum training L2, preserving the first on ties.
Relative residual at most 1e-12 is the admission criterion.

- T ends after the eight starts. Maximum 1,024 LM loss attempts after B.
- After eight refusals, form the eligible set from pairs one to five
  whose fit consumed 128 attempts. Preserve this prior definition including
  the exclusion of pair six. No retry if the eligible set is empty.
- J retries the first eligible pair with min(128, 1,024 minus spent).
  Skip the call if the remaining allowance is zero.
- N retries the first eligible pair with 128. R uses the same allowance
  on a uniformly drawn eligible pair. Every possible eligible count
  divides 60. N and R allow at most 1,152 attempts each after B.
- Start any retry from the original clipped affine seed with just the
  root additive bias removed. Apply the same cap to the fit and enclosing
  training objective. No warm start, further attempt or changed threshold.
  Always report actual work separately from ceilings. Reconstruction
  evaluations, B work and CPU are separate counters.

## Population and analysis

1. Replay B and live N on all 237 retained cases from
   [the prior screen](https://github.com/karlphillip/Genetik/commit/879c9c8c1c41130f65a3a7d37700a78bd8cc8347).
   Compare the new N record to the saved T-first prediction derived
   without assessment-driven selection. This includes 192 prior ordinary
   inputs, 32 second-solo stress cases and 13 regression cases. Verify
   the 139,391-attempt prediction on the 192, including 18 cases above
   1,024. Check that the 13 controls and all 15 T stress proofs survive.
   Require all prior N decisions, sources, expressions and scores to match
   on this host. Report any work drift. Do not pool these data with new cases.
2. Run all policies on four additional legacy inputs from
   [the adaptive study](https://github.com/karlphillip/Genetik/commit/b585ab11bd5b7ddaf69d5fae1f03c6737bf89760).
   Require retention of 131900332, 131900430 and 131900440 and
   no ninth J call at zero slack on 131901113. Record N separately.
3. Run all policies on 256 fresh unselected datasets from fixtures.py.
   The 96 sine-cosine products and 48 nonlinear products emphasize the
   bottleneck identified in previous trials. The other seven families
   contribute 16 each including biased, single-term and excluded shapes.
   IDs start at 137900000 with 100 times family index plus within-family
   index. Every fourth uses continuous parameters. Check disjointness of
   IDs and input hashes. Previously studied families limit generalization.
4. Close and hash all training records before assessing any returned
   expressions. Score train, 256 independent interpolation, 256 outside
   the training box and 27 boundary rows. Strict numerical hits require
   all four scores finite and each of the first three MSEs at most 1e-24.
   Primary outcome is exact restricted real identity, using polynomial
   expansion, sine and cosine parity and exact rational interpretation of
   parsed binary64 literals. Crosscheck with independent symbolic expansion
   and interval counterexamples. Expanded exponential results are separate.
   No identity is inferred from low MSE. Refusals count as misses.

## Decision fixed before scheduled fitting

Advance only to a broader test or design review if all of these hold.

- Complete, valid run and historical checks. No change to a T admission.
  No N losses of J proofs or strict hits on fresh cases. No new invalid output.
- On 256 fresh inputs require at least six net additional proofs against
  J, positive net proofs against R, and Holm-adjusted two-sided exact
  paired p below 0.05 for both. Report ties, family counts and per-ID
  discordances. Other comparisons are descriptive.
- N inclusive CPU and aggregate alternative LM attempts each at most
  1.10 times J on fresh inputs. Report conditional retry work, the number
  exceeding the original ceiling and how much of the gain costs extra.
- A pass here does not justify a default change or competitive claim.

## Limits

One sequential panel with 800 process CPU and 1,200 elapsed seconds
including scoring. Guard before each case. Each native child has 3 CPU
seconds, 10 elapsed seconds, 512 MiB address space. B plus any one
alternative at most 6 CPU seconds. Keep failures. Do not retry scheduled
fits. The 18 disposable tests, compilation and offline analysis have
separate limits. ARM64 replay verifies portability on the same inputs.
