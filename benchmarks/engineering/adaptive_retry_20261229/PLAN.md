# Adaptive LM retry after the full schedule

Prospective synthetic engineering test on public Genetik headers at
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. All code stays in the benchmark directory.
This experiment tests the value of relaxing a reservation while keeping
the original loss-attempt ceiling. It does not evaluate evolution,
competition, or sealed data.

## Fixed policy

Run B, the released fitNonlinearPair API and combined coefficient
reconstruction on acceptance, once per case. Inherit any accepted B
model. Only a residual refusal launches the six independent alternatives
in a deterministic shuffled order. Every fitter reads only its arm,
control draw and 128 training rows. No target, family, ID, ranking label
or assessment data are visible to the native fitting process.

T examines 52,992 combinations of transformed variables, squares and
products. As in the predecessor, retain 32 single and 128 paired terms
by centered affine fit, then rank them by residual after projection
onto feature and slope derivative columns. Break ties by affine rank.
Run two single and six paired starts with free intercept. Each uses
fitConstants with LM, gradient tolerance 1e-14, coefficient bounds ±2
and up to 128 loss attempts. Apply combined reconstructCoefficients.
Select the lowest training L2 with relative residual at most 1e-12
and prefer earlier starts in ties.

Eligible retry sources are paired starts 3–7 exhausting all 128 attempts.
The retry recreates the original seed without its outer intercept.
Retain the source rule of the earlier experiment even for the new ninth
start. The sixth pair in slot eight is never a retry source.

- F replaces slot eight with a retry of the first eligible pair when
  starts 1–7 all failed admission and there is an eligible pair.
- G completes T and on refusal retries the first eligible pair only
  if at least 128 attempts remain.
- J completes T and on refusal retries the first eligible pair with
  min(128, 1024 minus actual T attempts). Skip the retry if zero.
- V and W have the same limits and retention rules as J. V chooses
  the eligible pair with the smallest reconstructed relative training
  residual, preferring earlier slots for ties. W picks a uniform
  eligible pair via a draw on [0,60) modulo the number eligible.
  These secondary arms check sensitivity to routing.

At most one extra start. Set both the training objective budget and the
per-fit limit to the selected cap. No borrowing from B. Each extension
is capped at 1,024 fitting loss attempts. Reconstructing and screening
are separate work and count toward total policy CPU. Record starts,
per-trial caps, actual attempts, fit stop reasons, evaluation counts
and complete seed, fitted and reconstructed expressions.

## Inputs

- Eighteen retained regression cases in controls.json. Take **all 17**
  insufficient-slack cases from [the previous archive](https://github.com/karlphillip/Genetik/blob/8d84eabbd14755e150999ea61e5453723d6fe2f3/benchmarks/engineering/last_slot_displacement_20261229/evidence/predecessor.json)
  plus the independent last-slot incident 133900028. Verify target,
  control draw and all four split hashes against saved values. Check the
  previous B, T and F outputs, work and basis IDs for drift. These IDs
  are diagnosis only, excluded from every fresh comparison.
- 192 new synthetic cases, no rank or outcome filtering. Sixty-four each
  of nonlinear_product and sine_cosine_product, 16 each of cos_contrast,
  biased_product, sine_offset and the excluded triple_sin control.
  In each family, three quarters use simple dyadic coefficients, one
  quarter continuous draws. Use the fixed shuffled schedule in fixtures.py
  with IDs starting at 134900000, offset by 100 times family index.
- Disposable rehearsal uses IDs 66100–66111 only. Execute the main schedule
  once. Retain all failures without rerunning or replacing IDs.

Close and hash the training log before any assessment pass. Evaluate via
the public evaluator on training rows, 256 independent interpolation
rows, 256 rows in the cube of radius 1.4 strictly outside the training
cube of radius 0.9 and 27 boundary/zero probes. Check real identity by
exact rational interpretation of binary64 literals, polynomial expansion
and sine/cosine parity. Keep exponential expansion supplementary.
Use interval witnesses on returned expressions. Report strict hits
(maximum MSE on training, interpolation and outside at most 1e-24 with
finite predictions on every split) separately from proofs.

## Questions and safeguards

1. Does actual J recover the three prior primary proofs missed by G,
   IDs 131900332, 131900430 and 131900440? Report the exact-fit cap
   boundary separately. Require no ninth call on ID 131901113 at zero
   remainder, and exact retention of T's eighth-slot winner on 133900028.
2. On fresh data report paired restricted proofs, strict hits, refusals
   and measured CPU for J against G, T and F. The main new evidence for
   adapting the cap is the set of J-only proofs versus G. Require at
   least one fresh gain to claim the mechanism helped on this panel.
   Report caps and stops for all sub-128 attempts. Require zero changes
   to T's first eight trials and all admitted T outputs for G/J/V/W.
   J must also retain every G output. Require no invalid return or new
   excluded-shape acceptance. Compare J's aggregate policy CPU with G
   and F using a 10% overhead guardrail. Report F-only proofs explicitly.
3. V and W are exploratory. Use exact two-sided paired sign tests for
   J vs G, T and F on fresh restricted proofs, Holm adjust these three.
   J retains G by construction. Paired counts and per-ID evidence are
   central, the tests are descriptive. No tuning or changing the primary
   endpoint. A mechanism demonstration cannot establish general superiority.

The ordinary unprivileged CLI driver allows 800 process CPU seconds and
1,200 elapsed seconds inclusive through scoring. Native Release children
get 3 CPU seconds, 10 elapsed seconds, 512 MiB address space. A complete
B-plus-extension policy may use at most six CPU seconds. Record observed
usage. Compiling, rehearsal, sanitizer checks and offline analyses are
separate. No production change or automatic integration.
