# Nonlinear identity audit and bounded literal-reconstruction screen

## Decision

**No integration recommendation.** The policy R results are promising and
pass the numerical thresholds on the retained cases, but two fit calls lost
their returned-expression records to runner defects. They were not repeated.
Consequently, a full 240-case statement that no proved A identity was lost and
the complete aggregate CPU comparison cannot be independently established.
The frozen instruction says incomplete evidence is not acceptance. There is no
production change in this branch.

## Archived audit reproduction

The pinned audit at `8e2d4380cef37f03a0f779c33ce574883cdd6a10` was checked with
its source `SHA256SUMS`, 11 canonicalizer/proposal tests, exact selected-output
bindings, pinned training-row generator and interval checker. Replaying into a
fresh directory on this Jetson and comparing with `diff -qr` produced no file
differences. The host is AArch64, GCC 13.3.0. No row, key, counterexample,
neighbor-collision or regrouping count differed from the archived x86-64
result.

| Archived finding | Reproduced |
|---|---:|
| Accepted expressions with matching mathematical shape | 206 / 206 |
| Exact complete canonical identity after permitted offset handling | 0 / 206 |
| Extra nonzero outer offsets | 86 |
| Distinct adjacent-coefficient laws with identical 128 training output bits | 39, across 28 datasets |
| Product cases whose real-equivalent regrouping changed binary64 rows | 49 / 77; 125 rows |

All 206 returned expressions received an interval counterexample. There were
1,596 adjacent-coefficient alternatives examined. No absence-of-counterexample
was promoted to an identity claim. For 71850006, the target additive constant
is `0.32946319360690118`; changing only it to
`0.32946319360690124` preserves all 128 training output bits in the archived
fixture. The pinned 192-bit outward interval checker separates the laws at
`x0=0x1.53ba2086ed53cp-3`, `x1=0x1.ca63fd9730ca6p-1`. This is a concrete
non-identifiability example for those training rows, not evidence that the
alternative was in the coefficient generator's image.

The canonicalizer is sound only as a **restricted sufficient equality test**.
It treats parsed binary64 literals as exact rationals, expands addition,
subtraction and multiplication, orders commutative factors/terms, and applies
`sin(-u)=-sin(u)` / `cos(-u)=cos(u)`. Function calls remain opaque atoms;
division, transcendental identities, cancellation, like-term collection,
and zero-times-partial-function simplification are absent. Those omissions
create false negatives/unresolved key mismatches, not claimed proofs. Retaining
calls and multiplicity avoids erasing partial-function domains. Canonical real
identity is separate from execution order: the 49 regrouped product cases show
that real-equivalent trees can replay differently in binary64. The interval
checker is one-sided: a disjoint outward enclosure disproves equality; no
separation is unresolved. The four prospective negative controls below were
all disproved by that checker.

## Frozen fresh screen and execution accounting

Protocol and acceptance criteria were committed before the fresh run at
`de04034f1f39359affcc138e050ff364cced4b4f`. The exact assignment schedule is
240 IDs (`family*40 + regime*8 + replicate`), six families, five coefficient
regimes, eight replicates/cell. Coefficients and sample streams use separate
tagged SplitMix64-derived `mt19937_64` seeds; near-grid perturbation has a
third stream. Coefficient literals are the generated binary64 values printed
at 17 significant digits. No law text, coefficient regime, family label,
interpolation point or outside-box point entered fitting or policy selection.
The training decision ledger was committed at
`7833648d0b38d2682f9838c8b41b88b75315de6d` before the scorer ran. It contains
one row for every ID and the per-ID training input hashes.

Every scheduled ID invoked the solver exactly once. IDs 0 and 1 reached the
post-fit path but their fit expressions were not persisted: ID 0 exposed a
four-column parse-rejection response where the runner expected five; ID 1
then exposed the work-counter/expression field split bug. No ID was retried.
For IDs 2–239, the raw malformed output is preserved and a deterministic
training-only pass split the already saved work counter from the expression,
then completed the frozen policies without calling the solver again. Those
two IDs remain missing-output failures for all arms, separate from 24 actual
`residual` refusals among the other 238 calls.

The one-pass fit calls for IDs 2–239 used 64.168 process-CPU seconds total
(median 0.2573, maximum 0.5679; all below the six-second per-call cap). Their
recorded total wall time was 64.913 seconds. Summed work was 67,015,396 pair
visits, 1,669 starts, 104,602 fit-loss attempts and 924 projection checks.
Costs for IDs 0 and 1 were not captured and are not imputed. Policy evaluation
CPU on the retained records was 0.718 seconds for the shared original score,
then 0.369 (Z), 1.006 (R) and 0.807 (D) for proposal evaluations. Known
standalone base-plus-policy CPU was A 64.885 s, Z 65.255 s, R 65.891 s, D
65.692 s. R overhead was 1.55% versus A on the recorded calls. Dataset
generation, Python orchestration, the two missing solver costs and post-fit
assessment CPU are not included in those sums. They must not be read as a
complete 240-run end-to-end CPU total.

The fit executable also did not serialize `NonlinearPairFitResult::stage`, so
the archived/new candidate counts cannot be divided among original,
zero-intercept and intercept fitting stages. `fitLossAttempts`, starts, pair
visits and final status are retained for the 238 saved results; stage
attribution is unavailable rather than inferred from the final expression.

## Results

All accuracy hits below require the threshold on **training, interpolation,
and domain-valid outside-box MSE simultaneously**. MSE distributions are
computed over the 214 retained candidate outputs; missing outputs and solver
refusals remain misses in the 240 scheduled denominator.

| Arm | Candidate records | Proposals generated / admitted | Selected changes | Proved exact real identity | Disproved / unresolved | Joint 1e-24 | Joint 1e-12 | Full-training bitwise equal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A unchanged | 214 | 0 / 0 | 0 | 0 | 214 / 0 | 212 | 214 | 0 |
| Z offset | 214 | 106 / 96 | 3 | 0 | 214 / 0 | 212 | 214 | 0 |
| R simple fraction | 214 | 287 / 279 | 95 | 88 | 126 / 0 | 213 | 214 | 47 |
| D hundredths | 214 | 238 / 227 | 45 | 44 | 170 / 0 | 213 | 214 | 23 |

The two records lost before policies are not included as candidate records.
There were no invalid selected predictions among retained candidates. R also
had 43 candidates bitwise equal over all interpolation rows and 31 over all
outside-box rows; D had 19 and 14. These counts do not redefine identity.

| Family (40 each) | Candidate records retained | R proved | D proved | Joint 1e-24 A / R / D | Joint 1e-12 A / R / D |
|---|---:|---:|---:|---:|---:|
| log/radical | 35 | 14 | 8 | 35 / 35 / 35 | 35 / 35 / 35 |
| exponential product | 40 | 16 | 8 | 40 / 40 / 40 | 40 / 40 / 40 |
| sine product | 27 | 11 | 6 | 25 / 26 / 26 | 27 / 27 / 27 |
| cosine product | 39 | 16 | 8 | 39 / 39 / 39 | 39 / 39 / 39 |
| exponential sum | 39 | 16 | 8 | 39 / 39 / 39 | 39 / 39 / 39 |
| nested | 34 | 15 | 6 | 34 / 34 / 34 | 34 / 34 / 34 |

| Coefficient regime (48 each) | Candidate records | R proved | D proved | Joint 1e-24 A / R / D | Joint 1e-12 A / R / D |
|---|---:|---:|---:|---:|---:|
| dyadic | 42 | 42 | 1 | 41 / 42 / 41 | 42 / 42 / 42 |
| simple fraction | 42 | 42 | 0 | 42 / 42 / 42 | 42 / 42 / 42 |
| decimal | 43 | 4 | 43 | 42 / 42 / 43 | 43 / 43 / 43 |
| continuous | 44 | 0 | 0 | 44 / 44 / 44 | 44 / 44 / 44 |
| near-grid | 43 | 0 | 0 | 43 / 43 / 43 | 43 / 43 / 43 |

R's exact gains are concentrated where its bounded-denominator prior matches
the actual coefficient regime: it proved all 42 retained dyadic and all 42
retained simple-fraction cases. It proved only 4 decimal cases and none from
continuous or near-grid. This is evidence for a regime-conditioned post-fit
policy, not a general nonlinear solver improvement. R did not change a
continuous or near-grid selected candidate in these records. There were zero
observed outside-box MSE increases in those regimes. On all retained cases,
median MSE was:

| Arm | Training | Interpolation | Outside box | Median nodes / depth |
|---|---:|---:|---:|---:|
| A | 2.36e-31 | 2.45e-31 | 3.35e-29 | 16 / 6 |
| Z | 2.36e-31 | 2.45e-31 | 3.35e-29 | 16 / 6 |
| R | 1.38e-32 | 1.60e-32 | 8.30e-32 | 15 / 6 |
| D | 5.93e-32 | 5.35e-32 | 4.64e-30 | 15 / 6 |

On the 96 primary dyadic/simple-fraction slots, R had 84 observed exact wins,
zero losses and 12 ties against A; likewise against Z. The same result on the
94 IDs with retained fit records is 84 wins, zero losses, 10 ties, plus two
unavailable comparisons. Two-sided exact McNemar p is `1.034e-25` and Holm
adjusted p across R-vs-A and R-vs-Z is `2.068e-25`. These paired results are
strong for the available records, but do not cure the two missing outputs.
Against D on the primary slots, R had 83 wins, zero losses and 13 ties. Across
all 240, R had 83 wins and 39 losses versus D; D is the expected competing
prior on decimal-grid coefficients.

The four false-equation controls (one-step coefficient change, missing term,
wrong product argument, and a shift inside `log`) all have unequal canonical
keys and were independently marked `disproved` by disjoint interval
enclosures. Full witnesses are included in `results/fresh/per_id.jsonl` for
candidate-vs-target comparisons and in `summary.json` for these controls.

## Interpretation and next step

The optional postprocessor can recover exact coefficients for clean
dyadic/simple-fraction laws when the API already returns a usable structure.
It does not discover a missing structure: 24 calls refused at the API's
residual gate, and the postprocessor has no input for them. The 1e-12
numerical-hit count was already 214 for A; R's primary value is identity
recovery and smaller residuals, not additional threshold hits. Across all
regimes, R's 88 canonical identities do not mean the generating law is
uniquely identified by finite samples. The archived 39 bitwise-equivalent
neighbor laws remain a direct warning.

The frozen policy thresholds and observed comparisons are not relaxed. Since
two accepted fit outputs and their costs were lost, the formal decision is
**incomplete, no integration recommendation** despite the observed large
paired gain, low measured overhead, no measured strict-hit loss, and no
boundary-invalid outputs. The next engineering step should be a clean,
independent confirmation with a corrected, tested fixed-width runner that
persists the fit expression and resource record before any proposal/scoring
step. Use an entirely fresh dataset schedule and the same frozen A/Z/R/D rule;
do not rerun or replace these IDs. Only after a complete run verifies the
no-loss conditions should a separate API design be considered. Do not infer
general symbolic-regression competitiveness from this six-family synthetic
screen.
