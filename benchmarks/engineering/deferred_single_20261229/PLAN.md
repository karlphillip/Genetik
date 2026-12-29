# Deferred single-term fit

## Question

Can a live eight-start schedule preserve both the useful sixth pair and
the benefit of a full no-intercept retry? Can it lose a fit when only the
second single term is appropriate? This synthetic engineering screen tests a
specific routing change in an experimental wrapper. No production change,
competitive data or automated fallback in the public API is involved.

Production base is 7f9e845780d1c9442822dccf1d1a2b0dedd38aab.
The prior screen and post-hoc hypothesis are from
b585ab11bd5b7ddaf69d5fae1f03c6737bf89760. Its ARM64 replay is
eede8c1ae20fbbdaf6c5196e8eaef73cfaac8a30. The second single term was
never admitted on 786 distinct routed inputs in the earlier combined audit.
Those cases motivated this design. They contribute no new statistical evidence.

## Frozen population

- Thirteen retained controls from the preceding screen. Include ID 133900028
  where the sixth pair matters, and the twelve F-only proofs versus J.
  Check B/T/F/J decisions, starting indices, attempts and final expression
  against controls.json. Inspect any drift. Require D to preserve the incident
  and all twelve proofs.
- 192 unfiltered new IDs, generated before observing any of their fits by the
  schedule in fixtures.py. Base 135900000 plus 100 times family index plus
  the within-family index. 48 nonlinear products, 48 sine-cosine products,
  16 each cosine contrast, biased product, sine offset, triple sine, mixed
  argument and solo. Every fourth uses continuously sampled parameters.
  Solo varies its slopes, with fixed dyadic multiplier and offset.
  Triple sine is outside the proposed dictionary. Count refusals as misses.
- Separate adversarial diagnostic. From consecutive 136900000-series IDs,
  retain the first 32 where the second solo has the generating shape and the
  first does not, examining at most 2,500. Only rank the training screen.
  Use the generating shape for set enrichment only. Never select by fit,
  eligibility, convergence or held-out output. Keep all examined rankings and
  training hashes. Include B acceptances. Report each second-solo success,
  exclusive admission, displacement and associated losses. Require 32 cases
  and zero new D losses versus T on admitted returns, proofs and strict hits
  in this set. This targeted set cannot estimate prevalence.
- Disposable design probes use separate IDs below 100000. No dataset from a
  previous diagnostic is counted in the new comparison. Retain all failures.
  No replacement or retry of scheduled fits. Complete records are required.

## Training

All arms share the released nonlinear-pair fit plus coefficient reconstruction
(B). Run alternatives independently on residual refusal only. Preserve every
other B decision. Each alternative independently scores all 52,992 bases and
orders two singles and six pairs as in the pinned predecessor. No target shape,
family, parameters or assessment values reach the solver. Every ordinary start
includes the affine intercept. For a retry, delete just the root intercept
of the original training seed before LM and reconstruction. Restrict retries
to pairs 1 through 5 whose original call spent all 128 loss attempts.

- T fits both solos then all six pairs.
- F replaces pair six with the first eligible retry when no preceding
  start was admitted. Otherwise keep T.
- J runs T, and only on refusal with an eligible source and remaining
  attempts retries the first eligible pair, capped at min(128, 1024 minus
  T spent). J can use nine starts.
- D runs solo one then all six pairs. If all seven failed admission and
  at least one of the first five pairs exhausted its allowance, use the
  eighth slot to retry the first such pair. Otherwise fit solo two.
- W uses D's schedule and trigger but picks uniformly among those same
  eligible pairs. The fixed independent draw in [0,60) is exactly balanced
  modulo each possible count from one to five.

Choose the lowest training L2 among starts with relative residual at most
1e-12, resolving ties by the original T rank with retry last. Up to 128 LM
attempts per start, 1024 total per alternative excluding shared B. Report
reconstruction evaluations separately. Per call 3 CPU seconds, 10 seconds
wall and 512 MiB address space. B plus one alternative at most 6 CPU
seconds. Sequential runner including scoring at most 800 CPU and 1200
elapsed seconds with conservative stopping before starting another case.
Separate rank selection at most 150 CPU and 240 elapsed seconds. Record
independent analysis and build costs separately. CPU is process time,
including reaped children. This compares capped work, not identical runtime.

## Endpoints and decision

Close the training log before scoring any candidate. Use unchanged archived
definitions. Primary is a restricted real-function proof under exact rational
interpretation of parsed binary64 literals. Use commutative polynomial
expansion with signed sine and even cosine arguments. No equivalence
inference from MSE. Record independent interval counterexamples or unresolved
cases for mismatches. Strict requires finite evaluations including boundary
probes with training, interpolation and outside MSE each at most 1e-24.
Report per-family results, training-only admissions, CPU, attempts and
missing or displaced results separately. The independent SymPy check may
prove additional identities outside the restricted definition.

For advancement to broader testing require all of the following.

1. Complete valid replays and resource limits, all control and stress checks.
2. On the 192 fresh cases, preserve each T, J and F restricted proof and strict
   hit. Gain at least five net proofs over J. No new invalid predictions.
3. Positive proof gains over J and W on the fresh panel with both exact
   two-sided paired sign tests significant at Holm family-wise 0.05.
   Report ties and losses including W-only cases. Treat other comparisons
   as descriptive. Keep D summed inclusive CPU within 1.15 times T.

Even a pass here would justify broader confirmation only. Zero observed
losses cannot prove preservation for arbitrary data. ARM replay is a
portability check of identical cases, never another statistical sample.
