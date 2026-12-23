# Quadratic specialist proposal probe — Jetson report

## Decision

The bounded standalone fitter is a credible experimental component for
training-only quadratic proposals. It reproduces the five constrained
factorization cases, passes fresh full-support quadratic controls and declines
non-quadratic or numerically unreliable fits. Its scope is narrow: it does
not establish public `symbolicRegression()` benefit, recover the other
equation families in the archive, or justify production integration. Keep it
outside the production API and do not change defaults.

## Reproduction of the supplied findings

The supplied branch was fetched at
`49480d3794dc361035de72de0eaaa412b6d3d069`. Its archived Q inputs are replayed
on this Jetson build against the full degree-two feature family. The fitter
sees only the training `RegressionProblem`, grammar and bounded configuration;
the replay driver generates independent assessment points and uses the known
law only after fitting to score and run a polynomial coefficient-map check.

The supplied report's five missing structures each have a 33-node direct
signed-unit scaffold and a 31-node, depth-six shared-factor representation.
The prototype independently found the factor on all five archived cases.
Across all 280 archived rows:

| Outcome | Count |
|---|---:|
| Accepted quadratic proposal | 120 |
| Explicit numerical-fit decline | 160 |
| Factor path entered | 108 |
| Accepted factored proposal | 5 |
| No-factor accepted proposal | 115 |
| Exact real-polynomial identities established by coefficient-map check | 72 |

The no-factor ablation and enabled fitter were identical in ordered retained
support and expression representation on all 172 rows where the enabled path
did not choose factoring. No row accepted by the no-factor arm was lost by the
enabled arm. The enabled arm adds five accepted factored proposals. Of 108
factor paths entered, 103 did not produce an accepted candidate; those rows
also had no accepted candidate in the no-factor arm. This is a proposal-stage
result, not an evolutionary-search recovery rate.

Separately, I rebuilt and ran the supplied pinned audit and factor test from
commit `b6f4b527c9ad38681257d9de6e1feb3ef0bfb749`. The generated changed-row
TSV was byte-identical to the retained `reference/changed.tsv`, and the
supplied factor test passed. The audit reproduced the five changed seeds
`1128171977` (`poly3_sparse`), `1194572057` and `1365081779`
(`poly5_sparse`), and `1376925953` and `1311999755` (`sparsepoly8`). Its
recorded 280-search aggregate CPU is 9,823.235901 seconds. Existing aggregate
recovery results were reproduced unchanged: B 112/47/32, P 213/109/86, Q
171/123/118, and R 114/51/39 at the report's three joint thresholds. The
supplied offline factor ablation reproduced 115/115 three-split strict fits
and 71 coefficient-map identities without factoring, versus 120/120 and 72
with one pair. This is a replay of existing evidence, not new evolution.

All 120 accepted archived proposals had training, independent interpolation,
and wider-domain MSE at or below `1e-12`. In the accepted 120, medians were:

| Split | Median MSE | Maximum MSE |
|---|---:|---:|
| Training | 8.33e-34 | 1.18e-32 |
| Independent interpolation | 8.86e-34 | 1.44e-32 |
| Independent wider domain | 1.88e-33 | 2.71e-32 |

These are numerically strong polynomial fits, not by themselves proofs of
identity. I applied the retained `Fraction`-based symbolic polynomial checker
to the replayed expression and regenerated target equations. Across the 140
quadratic/cubic workload rows it classified 72 as proved exact real
polynomial equalities, 48 as correct polynomial support with coefficient
differences, and 20 cubic targets as unresolved by a degree-two candidate.
Among the 120 accepted proposals, the corresponding counts are 72 exact and
48 coefficient-only. This identity check interprets each parsed binary64
literal as its exact rational value; it proves equality as real polynomials,
not equal binary64 rounding for every input. The supplied upstream baseline
reports 71 exact identities for the corresponding archived refits; the extra
identity is within the set of five factor-recovered cases. The report's
broader baseline/Q recovery table and paired tests remain unchanged; this
probe does not replace those results.

The 160 declined rows comprise the nested, rational, trigonometric,
log/radical, cubic, exponential-product, out-of-class and Feynman-shaped
families. The degree-two proposal system is not a general equation solver.
Declines are appropriate and are not scored as search failures.

## Fresh standalone controls

One hundred independently seeded 33-node quadratic cases were generated with
three through six variables, a shared-factor pair, five quadratic terms and
one linear term. Coefficients and the remaining support varied across cases.
All 100 were accepted with the expected support, one legal shared factor,
31 nodes and depth six. Maximum coefficient error against the generated
quadratic was below `1e-10`. Training, independent interpolation, and wider
domain MSE maxima were `1.50e-32`, `1.58e-32`, and `2.32e-31`. The test's
`exact_identity` column only reports equality from its faster binary64
coefficient-map helper and is not used as symbolic proof. One separate
integer-grid control is proved by that construction's exact, unit-coefficient
polynomial identity check.

The generated cases deliberately test the one-factor representation and do
not estimate general recovery probability. Separate controls cover a
non-factorable disjoint support, a denser model, non-polynomial sine
interaction, small/large response scaling, zero response, coefficient bounds,
repeated rows, narrow-domain conditioning, near collinearity, independent
noise, an underdetermined basis, restricted grammar, explicit work/memory
limits, deterministic repeat and four concurrent calls. They assert an
explicit decline or a legal bounded result as appropriate.

## Resource and runtime measurements

Release command used C++20, GCC 13 on ARM64, `-O2 -DNDEBUG
-ffp-contract=off -fno-fast-math`. The synthetic test's elapsed time includes
its one hundred fits and controls. The 280-row standalone replay performs two
fits per input (factor enabled and disabled).

| Run | Process CPU | Elapsed | Peak process RSS |
|---|---:|---:|---:|
| Fresh standalone test suite | 14.68 s | 14.63 s | 10,752 KiB |
| 280-input enabled/disabled replay | 26.05 s | 26.09 s | 10,752 KiB |

Within the 100 fresh factor cases, per-fit constructor elapsed latency was
0.049–0.260 s (median 0.123 s; measured with `steady_clock`, not process
CPU). Charged work was 234,115–724,435 units (median 413,172),
under the 100M ceiling. The conservative workspace estimate was 189,814–
400,024 bytes (median 283,197). Peak simultaneously live bytes observed by
the test's C++ allocation hook were 126,732–293,960 (median 201,048). The
allocation hook covers ordinary C++ `new`/`delete`, not direct malloc/mmap,
allocator metadata or every platform allocation route; process RSS is given
separately. These measurements are far below the 64 MiB limit, but do not
prove the estimator for arbitrary row counts or allocator implementations.

The run counts response-scale scanning, basis construction, feature scaling,
both QR work estimates, ranking, expression construction/refit and final
scoring. Its initial target scan is charged before the scan. The arithmetic
bound and preallocation checks are local to this prototype. The 100M counter
is a documented unit budget, not a count of machine instructions.

## Comparison with existing fitting

The `rational_compare.cpp` control gives Genetik's existing
`multivariate_rational::fit` the same 256 two-variable quadratic training
observations, a degree-two numerator and degree-zero denominator, with a
31-node/depth-eight expression limit. At depth six, the existing solver's
materialized form exceeded the limit and declined; the separate comparison
uses depth eight so both can express the same simple polynomial. The
quadratic probe returned 11 nodes, zero training MSE and 54,746 work units;
the existing rational solver returned 27 nodes, training MSE `5.60e-36` and
23,481 reported linear-algebra operations. Those counters have different
definitions and are not directly comparable. This is an offline fitting
comparison only. Neither solver is run inside an evolutionary population,
and equal error does not mean equal runtime cost or equation-discovery
performance.

The public `fitConstants()` control in the standalone tests is deliberately
capped at 32 loss attempts, two LM iterations, six objective evaluations and
three Jacobian evaluations. Its measured training loss is about `0.3715` on
that small control. That is not a fair optimizer benchmark and is included
only to show how the separate bounded QR proposal differs under this severe
cap. It is not evidence that the new solver is generally better than public
constant fitting.

## Correctness and limitations

- The fitter contains no seeded random choices, reads no assessment rows and
  does not alter an evolutionary RNG stream. Repeated and concurrent calls
  return identical representations and work counters.
- Every final expression is checked by Genetik's grammar/limit validator and
  ordinary checked evaluator. A candidate is returned only after its fitted
  expression is evaluated on training rows and passes the normalized SSE
  threshold.
- The scale rule is based on centered response variation. Zero/degenerate
  response, insufficient rank, poor pivot ratio, coefficient bounds,
  resource limits and a poor normalized training fit have distinct decline
  statuses.
- Factorization changes binary64 operation order. It is not claimed to
  preserve bitwise predictions. It is refitted after materialization and
  scored through the actual evaluator. Exact identity is reported only when
  the separate polynomial map check succeeds.
- The finite search covers the degree-two monomial family only, up to eight
  variables and the configured row/feature caps. It cannot discover cubic,
  rational, trigonometric, logarithmic, radical, exponential or nested
  non-polynomial equations. A quadratic approximation passing a tolerance
  would still not prove the target law.
- The strict normalized residual threshold can abstain on noisy data and can
  be sensitive to finite-sample conditioning. It is a proposal acceptance
  criterion, not a universal statistical test.
- No full evolutionary search, public symbolic-regression API comparison,
  incumbent replacement, or matched CPU discovery campaign was run. The
  results do not establish end-to-end benefit or production readiness.

## Engineering recommendation

Keep this implementation on the engineering branch. It establishes that a
bounded, training-only quadratic specialist can recover the five constrained
factor cases and produce stable exact-support fits on the synthetic
factorable controls. It does not yet justify a public production component:
the acceptance policy against an evolutionary incumbent, integration cost,
non-quadratic abstention behavior in end-to-end search, and computational
tradeoff all remain unmeasured. A separate, narrowly scoped public-API
experiment could compare a proposal-only provider against the same search
without proposals, using fresh data and training-only selection, before any
production integration is considered.
