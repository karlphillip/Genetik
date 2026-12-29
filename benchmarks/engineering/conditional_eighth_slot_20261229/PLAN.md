# Does conditional reuse of the eighth fit improve discovery?

This isolated synthetic engineering benchmark tests a training-only policy
through public Genetik APIs at `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
The [development replay](https://github.com/karlphillip/Genetik/tree/06671e147434df313090b728a78a3ddd53d51ebf/benchmarks/engineering/structural_confirmation_20261229)
and [ARM64 replay](https://github.com/karlphillip/Genetik/tree/179c5810cce7c021a0cbae6f4c0b7ad674f5089d/benchmarks/engineering/structural_confirmation_20261229/arm64-jetson)
share the previous 272 inputs. Those inputs suggested a conditional
policy. Exclude all of them from this test. No production changes,
evolutionary searches, sealed inputs or external competitors.

## Fixed panel

Execute the seeded shuffle in fixtures.py once. IDs equal 131900000 plus
100 times family index plus the zero-based replicate. Even replicates use
simple dyadic coefficients. Odd replicates use continuous draws stored
in binary64. Each replicate independently selects coefficients, signs,
permutation of the three variables and disjoint seeded input streams.

- Primary: 56 draws in each of triple_exp, trig_times, mixed_argument,
  cos_contrast, nonlinear_product and square_exp. Total 336.
- True intercept controls: 24 each of biased_exp, biased_product and
  biased_trig. Total 72. These mattered because deleting every intercept
  harmed the previous control panel.
- Earlier coverage: eight each of exp_pair and cos_difference.
- Excluded shapes: eight each of triple_sin and nested_sum.
- Transfer: 20 each of two new compositions, sine_cosine_product and
  exp_contrast. Both belong to the grammar. Their selection deliberately
  stresses a cosine partner. Keep this stratum separate.
- Total 480. Fifteen disposable IDs below 40000 are excluded.

The native executable sees 128 uniform samples in [-0.9,0.9]^3 with
noiseless targets, arm letter and a control draw. Family, formula, ID,
held-out rows and evaluation results stay outside the fit process. Save
all training choices before scoring them in separate processes on the
128 training rows, 256 independent interpolation rows, 256 rows in
[-1.4,1.4]^3 strictly outside the training box and 27 boundary/zero
probes. Keep data and expression hashes or full expressions.

## Policies

B is the released fitNonlinearPair followed by combined
reconstructCoefficients on acceptance. Share B's call across policies.
Only a residual refusal triggers the four alternatives. All inherit the
same accepted B expression when there is one.

Each alternative independently screens the 52,992 combinations in
screen.cpp. The nine variable and quadratic atoms produce 1,152 main
terms and 45 optional partners. Rank by centered affine fit, keep 32
single and 128 paired terms, then rank within each group by residual
after projection on the features and their slope derivatives, breaking
ties by original rank. All use two singles and the same first five pairs,
with free intercepts. For each of the eight fits use the public LM
implementation with 128 loss attempts, gradient tolerance 1e-14 and
coefficient bounds ±2, followed by combined coefficient reconstruction.

- T always uses the sixth-ranked pair with its intercept for slot eight.
- C also uses that pair unless none of the seven fits has relative
  training residual at most 1e-12 after reconstruction and at least one
  pair spent all 128 attempts. In that case select the capped pair with
  smallest such residual, breaking ties by earlier slot. Fit it from
  its original literals, removing only the outer intercept addition.
- R uses the same trigger, eligible set and removal, choosing a capped
  pair uniformly instead. Take a seeded uniform draw in [0,60) modulo
  the eligible count, which is always a divisor of 60.
- F uses the earliest eligible pair under the same trigger. It tests
  whether the original tangent ordering already suffices.

Every extension uses exactly eight starts, including on early success.
Among admitted fits select the smallest training L2, preserving the
earlier fit on a tie. Refuse when no candidate qualifies. Independently
check equal shortlists, identical first seven trials, the trigger and
choice from logged prefix information, the original expression minus
the final addition, and the winner and work counts. Verify identical
final trials whenever arms select the same last action.

## Decision fixed before training

The primary outcome is restricted exact real-function identity on all
336 primary datasets. Interpret parsed binary64 literals as exact
rationals. Use polynomial expansion over recursively canonicalized
sin, cos and exp terms with odd/even symmetries for sine and cosine.
Preserve exp as an atom. Counterexample witnesses, unresolved cases and
refusals count as misses. A witness contradicting a proof fails validation.
Expanding products of exponentials separately is supplementary. The
secondary strict hit requires MSE ≤ 1e-24 on training, interpolation and
outside samples, with all four splits finite. Neither criterion asserts
bitwise equality or behavior outside the included grammar.

Use two-sided exact paired sign tests for C versus T and C versus R
on restricted identity. Adjust both with Holm. Require at least 10 net
new proofs over T, at least 6 over R and both adjusted p < .05.
The comparison with F is descriptive. Report whether choosing by training
residual adds anything over F before recommending the more complex rule.

Require no net loss for C vs T in either proof count or strict hits on
each primary family and on the pooled transfer stratum. Retain every
individual T proof and strict hit across all original and shifted controls
(indices 6 through 12). Require zero accepted excluded shapes, no invalid
predictions, and aggregate primary CPU for C including B at most 1.10
times both T and R. Count all scheduled cases. No post-hoc substitutions.
A pass supports portability and independent engineering review only.

## Budgets

Keep single-process serial execution in shuffled alternative order.
Use 3 CPU seconds and 10 elapsed seconds per native invocation, with a
512 MiB address-space bound, 6 CPU seconds per B-plus-extension policy.
Include process startup in attributed CPU. Count shared B only once
in physical totals. Use a runner ceiling of 800 process CPU seconds and
1200 elapsed seconds through scoring, including Python overhead and
compression. The runner stops launching datasets before its full
budget and records usage. Builds, disposable tests and offline analysis
run separately. Any failure, missing row or cap violation prevents
acceptance. Preserve failures and never retry scheduled IDs.
