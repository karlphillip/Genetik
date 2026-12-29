# Identifiability of the full ninth-start coefficients

Pinned input [x86-64 archive](https://github.com/karlphillip/Genetik/commit/b32cf3ec94bef77b3789f8ce1feb47e22462dcb8)
and production [base](https://github.com/karlphillip/Genetik/commit/7f9e845780d1c9442822dccf1d1a2b0dedd38aab).
This is a post-hoc engineering probe of a known panel. Its outcomes were
already viewed when the hypotheses were formed. It provides feasibility
evidence only. No new datasets, structural search, change to Genetik,
target campaign or ranking of frameworks.

## Question

The previous N arm had 144 restricted identities on 192 grid cases but
zero on 64 continuous cases, despite 48 strict hits there. Is the
remaining discrepancy always inevitable from binary64 observations?
Test whether training-only refinement plus local search over representable
coefficients and product evaluation orders can recover additional real
identities. Check separately for observational ambiguity.

## Fixed sample and fitting

Use all 256 fresh IDs of the prior archive, exactly once. Keep the 61
refusals as misses and preserve every expression on failed or ambiguous
proposal selection. No truth terms, variable correspondences, assessment
rows, family or grid flags enter the optimizer. Give the worker only an
incumbent and the 128 training rows. Freeze its output log before scoring.
Use actual public Genetik parsing and evaluation to validate each chosen
model. Each proposed replacement must reproduce every training target
bit including signed zero. An incumbent already doing so is retained.

For the other incumbents remove additive terms with a literal multiplier
of magnitude below 1e-8, including small offsets, in the supported grammar
only. Keep other signs, features, variables and all additions. Carry out
three analytic Gauss-Newton updates by QR at 40 decimal digits using exact
binary64 data as input. Use an occurrence-wise independent model and
optionally a tied model, grouping magnitudes within 1e-7 of the first
member and preserving individual signs. Start tied groups at the mean
magnitude. No penalty for additional parameters. Round to binary64.
For a neighborhood enumerate the center and the nearest two neighbors
on each side independently per parameter. For product order include each
local choice of the first pair for a three-factor product, original first.
Preserve the relative index of every literal when regrouping.

- N is the archived incumbent.
- P checks only the independent center on the retained tree.
- I also checks the independent neighborhood with the original grouping.
- A also allows product regroupings.
- U also admits the union with the tied-neighborhood results.

These are views of a single training trace. For each policy, accept
only one distinct matching literal vector in occurrence order, counting
different product orders as the same vector. Use the first matching
order for that vector. Two or more matching vectors force abstention.
This is uniqueness within the stated neighborhood, never a global proof.
Use no held-out labels or symbolic proofs as tie breakers.

## Decision and controls

Primary comparison is U versus N on all 64 continuous cases. Advance only
to a disjoint experiment if U adds at least eight restricted identities,
preserves every N identity and strict numerical hit across all 256 cases,
introduces no invalid model, and every changed U expression is a proved
identity. Other policies are ablations. Report all wins and losses and
every counterexample. No inferential p-values for a previously seen panel.
Report the continuous subset and grid guardrails separately.

Apply the prior restricted real algebra and crosscheck with independent
SymPy expansion and interval witnesses. Strict means finite scores on all
four splits with training, interpolation and outside MSE each <=1e-24.
Real equality is distinct from reproducing a finite set of rounded outputs.

After choices close, check the following oracle controls independently
of selection on all 64 continuous generating laws, including refusals.

1. Verify that evaluating each generating tree reproduces its labels.
   Move every nonzero literal occurrence one representable step up and
   down, once independently and once with identical magnitudes coupled.
   Check exact training bits and report any real-unequal collisions.
2. Enumerate alternative product groupings of each true law. Check how
   often preserving the real expression changes binary64 predictions.
3. Add a fixed 2^-80 intercept to the generator as an explicit negative
   control for behavior beyond the fixed model class. A nonzero real offset
   changes the real function by construction. Check if finite training
   predictions reveal it. Do not mix this control with same-tree results.

## Limits

Per QR search up to six literal occurrences, 27 product layouts,
5^6 vectors per mode, 5 million row evaluations for the exact-match
screen per mode, 256 stored hits per mode. Abort on overflow or invalid
data. One worker per returned N expression, one at a time, 512 MiB
address space, eight CPU and 15 elapsed seconds per training worker,
400 process-tree CPU and 600 elapsed seconds through train-log closure.
Use separate 240 CPU / 360 elapsed seconds for the offline assessment
on each platform. Keep test, build and verification calls separate.
No retry of scheduled training, no tuning from these results.
