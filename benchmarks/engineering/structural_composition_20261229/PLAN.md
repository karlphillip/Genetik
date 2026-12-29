# Bounded structural composition screen

This is an experimental synthetic engineering benchmark on Genetik
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. The question is whether ranking
whole expression structures by their potential after small coefficient
changes improves discovery over ranking by their current training error.
The exercise tests implementation feasibility for a narrow grammar. No
external framework, historic assessment data or production behavior is involved.

## Schedule and separation

Run `fixtures.schedule()` once, in its deterministic shuffle. IDs start at
129700000 plus 100 times the zero-based family and the within-family
index. Each synthetic problem has three permuted variables. Explicit
fixtures in `fixtures.py` define signs, coefficients and all distributions.
Even indices use dyadic coefficients and odd indices use continuous draws
stored as binary64. Each split has its own seeded input stream.

- Six covered families with 16 cases each. Three come from the earlier
  missed structures (triple_exp, trig_times, mixed_argument). The other
  three (cos_contrast, nonlinear_product, square_exp) exercise additional
  compositions of the same grammar. They are designed tests, not blind
  discovery of arbitrary function classes.
- Two previously supported families (exp_pair and cos_difference) and
  two deliberately outside the grammar (triple_sin and nested_sum), eight
  cases apiece. Report them separately.
- Training uses 128 uniform samples from [-0.9,0.9]^3. Freeze fitted choices
  before scoring on 256 new in-box rows, 256 rows in [-1.4,1.4]^3 strictly
  outside the training box and 27 boundary/zero probes. Fit processes get
  only the three columns, target values, arm and a randomization seed.
  No law, family, test input or held-out prediction enters the search.
- Development checks (IDs below 10000) are excluded. Never rerun a failed
  scheduled case. Missing records or resource violations make the screen
  incomplete. Keep failed invocations and reasons.

## Policies

B calls the released `fitNonlinearPair()` and applies the released
`reconstructCoefficients()` with the combined policy if accepted. Reuse
the exact same B outcome for all three policies. Only a residual refusal
triggers an additional search. All other statuses pass through. This is
a benchmark-local conditional test, with no change to the library.

Generate nine atoms (variables and unordered quadratic products including
squares). Combine any two distinct atoms u,v inside sin, cos or exp as
g(su + tv), or multiply two independently transformed atoms g(su)h(tv),
allowing one raw factor. Use a single starting magnitude 0.625, distinct
signs for exp, both relative signs for sums, and independent free slopes
during fitting. Each of 1,152 such terms is used alone or with any of 45
raw/transformed atoms added. Fit outer amplitudes and intercept by centered
linear least squares. Reject a near-singular pair (relative determinant at
most 1e-10). Rank the 52,992 combinations by unconstrained affine residual,
then clip seed coefficients to ±1.99. Keep 32 single and 128 paired starts.

Every alternative actually computes both rankings on the same shortlist.
The tangent score projects the centered response on the centered features
and their slope derivatives using two-pass modified Gram-Schmidt. This
optimistic score is only a way to prioritize fits. Derivatives never enter
the selected expression.

- A uses the first 2 single and 6 paired affine starts.
- T takes the same counts with lowest tangent residual, breaking ties by
  affine rank. This is the prespecified challenger.
- R samples uniformly without replacement within the two shortlists using
  the same counts. This control already benefits from affine screening.

Use independent processes in shuffled order and recalculate both screens
in each arm. All eight starts run even after a hit. Each uses public
`fitConstants()` with Levenberg–Marquardt, ±2 bounds, at most 128 loss
attempts and 1e-14 gradient tolerance, then combined coefficient
reconstruction. Rank finite admissible proposals (relative training L2 at
most 1e-12) by strict training L2 improvement, with earlier starts preferred
on ties. Return no model if none is admitted. Report the first appearance
of target support through shortlist, fit slots and final selection. Erasing
coefficients can overstate representability.

## Decision and cost

Primary endpoint is exact restricted real identity on the 96 covered
cases. Treat binary64 literals as exact rational numbers. Canonicalize
addition and multiplication as polynomials with recursively canonical
sin/cos/exp atoms and use odd/even symmetries only for sine and cosine.
Check candidates independently with the repository interval witness code.
A disjoint interval contradicting a proof fails validation. Refusals,
witnesses and unresolved models count as misses. No identity here implies
bitwise execution equivalence. Secondary numerical hits require finite
probes and MSE ≤ 1e-24 on each of training, interpolation and outside.

To recommend T for independent replication require at least 24 net exact
gains over B and 8 each over A and R on the covered panel, two-sided exact
paired sign tests passing Holm at .05 across the three contrasts, no net
exact loss by covered family against A, preservation of B strict numerical
hits, no accepted out-of-class model and no new invalid prediction. Require
aggregate T process CPU including B at most 1.20 times each of A and R
including B. Describe A vs B and A vs R as exploratory. No automatic PR.

All alternatives have identical screen and start limits. Actual loss
attempts and CPU may differ. Apply one common six-process-CPU-second ceiling
per policy including B, with three CPU seconds and 10 elapsed seconds per
individual fit process and a 512 MiB address-space cap. Total panel budget
is 420 process CPU seconds and 720 elapsed seconds including scoring.
Bound the execution command externally as well. Record actual process CPU
including startup, separate internal screen timing and wall duration. Do
not charge reused B calls again to physical totals. Keep raw selections,
input hashes, run order, scores, failures, budgets, toolchain and source.
