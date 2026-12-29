# Can last-slot reuse discard an admissible fit?

A synthetic engineering stress test on the unmodified public headers at
`7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. The question is whether
the conditional eighth slot from [the previous study](https://github.com/karlphillip/Genetik/tree/d1e33642bec65f414376445204a6266e31cb161d/benchmarks/engineering/conditional_eighth_slot_20261229)
can cause a lost fit even when none of the first seven starts was admissible.
This experiment tests existence. No prevalence estimate or hypothesis test
will be based on an enriched or paired panel.

## Unchanged policies

Each solver child gets only 128 uniform training samples in the cube
[-0.9,0.9]^3 with noiseless targets, an arm code and a control draw.
B is fitNonlinearPair followed by combined reconstructCoefficients on
acceptance. Share B across all policies. Only a residual refusal launches
alternatives. A successful B supplies the common output.

The alternatives independently rank 52,992 combinations by centered affine
fit, retaining 32 single and 128 paired terms. Rerank within groups by
residual after projection onto feature and slope derivative columns,
breaking ties by affine rank. Fit two singles and the first five pairs
with a free intercept, using fitConstants with LM, 128 loss attempts,
gradient tolerance 1e-14 and coefficient bounds ±2. Apply public combined
reconstruction to each. Require relative training residual at most 1e-12
and choose minimum training L2 with earlier starts winning ties.

- T also fits pair six with a free intercept.
- C, F and R normally use the same eighth start as T. When all seven
  earlier starts failed admission and at least one of the first five pairs
  exhausted its attempts, replace the eighth start with a capped pair's
  original seed, deleting its outer intercept. C picks the best post-refit
  relative residual, F the earliest, R a uniform capped pair.
- G completes T unchanged. Only on T refusal with at least 128 remaining
  attempts out of 1,024 and a triggered F substitution may G run F's
  replacement as a ninth start. No pooling with B. This relaxes the
  eight-start limit. Count extra LM calls, attempts, reconstruction
  evaluations and CPU separately. It is an experiment on using slack,
  with no claim of equal total work.

## Sampling before any scheduled fit

The deliberate challenge is based on the sixth pair's structural rank.
One disposable development block of 400 screens (IDs 61100–61499, prior
generator) and two T fits suggested an exp-sum with smaller slope could
expose a loss. Additional disposable test IDs 64000–64011 cover the new
runner. None belongs to this panel.

Generate translations in pairs. Even ID gets a base law. Odd gets the same
law plus a genuinely nonzero dyadic offset. All sampled input locations are
identical across each pair. The two base families, up to input permutation,
are a exp(b(xy+z)) + c cos(dx) and a sin(bxy) exp(dz) + c cos(by).
Draw magnitudes from {3,4,5,6,7}/8 and signs as in fixtures.py.

1. For i=0..2499, consider even ID 132900000+2i with the exponential sum
   family and b drawn from {3,4}/8. Evaluate **only** the shifted member
   in K mode to get T's eight basis IDs, before any LM calls. Keep the
   first 32 pairs whose target nonconstant support occurs only in slot
   eight among those IDs. Stop at 32 or the scan limit. Keep the entire
   selection trace. The oracle uses the generating shape for enrichment
   only. No target, family, rank label or assessment values go to a fitter.
2. Add 16 unfiltered translation pairs per family, IDs 132910000–132910063,
   with ordinary slope draws. Their results stay separate.
3. Shuffle with the fixed seed in fixtures.py. Run every scheduled ID once.
   No rerolls or outcome-dependent replacements. Close and hash all
   training results before scoring four splits in separate processes.
   Use 256 independent interpolation rows, 256 rows in the cube of radius
   1.4 strictly outside the training box and 27 boundary/zero probes.

## Decision and limits

A single T admission displaced by C or F falsifies universal retention.
Report strict numerical hits (maximum training, interpolation and outside
MSE at most 1e-24 with all samples finite), restricted exact identities,
counterexamples and refusals separately. Exact rational expansion treats
unary calls as atoms after argument normalization and sine/cosine parity.
Keep expanded exponential identities supplementary. Neither proof system
implies identical binary64 execution. Check every G prefix against T and
each extra trial against F. Any deviation or loss of T is a defect.
Give the saved 480-case predecessor the same G rule by offline trial
selection only. No additional timing or independent observations from it.

Use unprivileged CLI execution. Rank generation allows 150 process CPU and
240 elapsed seconds. The fitting and scoring panel allows 400 process CPU
and 650 elapsed seconds inclusive of the Python runner. Each native child
has 3 CPU seconds, 10 elapsed seconds, 512 MiB address space. B plus any
one alternative must fit 6 CPU seconds. Compilation, tests and offline
verification are separate. No evolution, competitive campaign, production
change, integration decision or automatic policy selection.
