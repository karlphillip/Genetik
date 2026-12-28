# ARM64 nonlinear identity confirmation

## Result

The frozen 240-case A/Z/R/D comparison completed and replayed on AArch64.
The preregistered R acceptance criteria pass on this portability panel. The
exploratory pooled R+D policy also selects **136 exact restricted-canonical
identities out of 240**, exactly matching the x86-64 result and selecting the
same policy winner for every ID. This is strong portability evidence for a
fresh prospective confirmation, but the pooled rule was first examined after
the x86 results; this replay is not a preregistered independent test of that
combined policy and does not qualify an API or production change.

The assignment branch was pinned at
`4030aa95395307ec86fe2a353953e6875816f124`; its production reference is
`64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`. The reference branch was not
modified. New per-ID records are in `results/arm64/`.

## Archived identity and numerical audit

The earlier audit was rerun from its pinned source and predecessor evidence.
Its 11 tests passed, the strict native row inspector rebuilt on the Jetson,
and the generated `cases.jsonl`, `alternatives.jsonl`, and `summary.json`
matched the retained results byte for byte. It found:

* 206/206 accepted fits had the target's nonlinear structural shape after
  diagnostic removal of an extra outer offset, but 0/206 had a complete exact
  canonical key after that removal. All 206 had interval counterexamples.
* 39 of 1,596 adjacent-binary64 coefficient alternatives, across 28 datasets,
  reproduced every training output bit. Each was separately disproved as the
  same real function by a finite-point interval witness.
* Replacing `(b*x_i)*x_j` with `b*(x_i*x_j)` changed binary64 output bits in
  49/77 applicable cases and 125 training rows while retaining the same real
  mathematical function.

The canonical key is conservative: it treats each parsed finite binary64
literal as its exact rational value; distributes only `+`, `-`, and `*`; sorts
terms and factors; and applies sine oddness and cosine evenness recursively.
It retains function calls and multiplicity, including zero-scaled partial
calls. It does not divide, cancel, approximate transcendental functions,
remove terms, or infer equality from a sample. Equal complete keys prove a
real-function identity in this restricted grammar on the common domain.
Unequal keys are not a disproof. A disjoint outward interval enclosure at a
finite point where both expressions are defined is a counterexample; failure
to find one remains unresolved. Mathematical identity and binary64 execution
equality are reported separately.

The 11 archived canonicalization/witness tests and the 20 confirmation
runner/audit tests passed. The bundled x86 evidence manifests and audit also
reproduced. The ARM audit in `results/arm64/audit.json` independently checks
each request/receipt digest, fit response, training-only proposal list and
selection, plus each canonical result or interval witness.
The four bundled wrong-law controls (one-step coefficient, missing term,
wrong product argument, shifted log argument) were all interval-disproved.

As an additional arithmetic check, I compared the interval implementation's
point enclosures with 120-digit values for 515 each of `exp`, `sin`, and
`cos`, and 266 `sqrt` and 265 `log` evaluations; every computed enclosure
contained the independent value. `log` on the least positive binary64
subnormal returned `Unknown` because the fixed-point interval included zero,
which is a safe limitation rather than a counterexample. Details are in
`results/arm64/interval_spotcheck.json`.

## Frozen primary panel on ARM64

There were 240 scheduled fits: 219 accepted expressions and 21 `residual`
refusals. There were no missing or malformed receipts and no retries. Each
policy was scored from the same saved fit. Candidate generation and policy
selection only saw training rows and training L2 scores.

| Policy | Exact real identities | 3-split MSE ≤ 1e-24 | 3-split MSE ≤ 1e-12 | Candidates |
|---|---:|---:|---:|---:|
| A, unchanged | 0/240 | 214/240 | 219/240 | 219 |
| Z, offset only | 0/240 | 214/240 | 219/240 | 219 |
| R, denominator ≤ 32 | 94/240 | 216/240 | 219/240 | 219 |
| D, hundredths | 45/240 | 217/240 | 219/240 | 219 |

On the 96 dyadic/simple-fraction primary cases, R versus A and R versus Z
each had 91 proof wins, 0 losses, and 5 ties. The two-sided exact McNemar
`p = 8.08e-28` for both comparisons; Holm-adjusted `p = 1.62e-27`. R gained
46 dyadic and 45 simple-fraction identities. Its other 3 identities were
decimal cases. It found no exact identity in continuous or near-grid cases.
The original policy gates also held: no baseline identity was lost (A had
none), no baseline strict numerical hit was lost, no selected result became
invalid on sampled or boundary points, and R's standalone estimated process
CPU overhead was 3.20%, below the 15% threshold.

| Family | R identities | D identities |
|---|---:|---:|
| Log/radical | 17/40 | 8/40 |
| Exponential product | 17/40 | 8/40 |
| Sine product | 12/40 | 6/40 |
| Cosine product | 15/40 | 8/40 |
| Exponential sum | 17/40 | 8/40 |
| Nested | 16/40 | 7/40 |

All 219 returned A and Z expressions were interval-disproved. R had 94
canonical proofs and 125 interval counterexamples; D had 45 proofs and 174
counterexamples. The remaining 21 entries in each arm were solver refusals,
not mathematical failures of an exported expression.

For numerical recovery, the threshold is MSE on each of training,
interpolation and exterior assessments. At `1e-24`, R improved 2 cases over
A; at `1e-12` the 219 accepted fits hit in both. Median train/interpolation/
exterior MSE was `1.72e-32 / 1.66e-32 / 7.45e-32` for R, compared with
`4.99e-31 / 5.01e-31 / 7.53e-29` for A. D's medians were
`6.55e-32 / 8.09e-32 / 9.36e-30`. Numerical hits do not establish equation
identity.

Among R's 94 real-identity proofs, 52 matched every training prediction bit,
41 matched all interpolation rows, 36 matched every row on all three splits.
The rest are still real identities; they differ only because algebraic
regrouping changes finite-precision execution. R's median expression size was
15 nodes at depth 6; A's was 16 nodes at depth 6.

## Exploratory pooled R+D recount

The recount begins with the A fit's training L2, visits admitted R candidates
in their recorded order and then admitted D candidates, and keeps only strict
training-L2 improvements. Exact ties retain the earlier candidate. No target,
family, regime, assessment row, interval result, or test score enters this
choice. The audit regenerates every proposal list and validates each selected
expression against its stored mathematical disposition.

| Winner selected from | Count |
|---|---:|
| A | 82 |
| R | 95 |
| D | 42 |
| No candidate (fit refusal) | 21 |
| **Total** | **240** |

Of the 219 returned fits, the pooled rule selected 136 proved identities and
83 interval-disproved candidates. It yielded 218 three-split hits at `1e-24`
and 219 at `1e-12`. Median MSE was `1.16e-33 / 1.20e-33 / 4.37e-33` across
training/interpolation/exterior data. It had 74 candidates bit-identical on
all training rows, 59 on all interpolation rows, 50 on all exterior rows,
and 50 identical on all 640 rows. Median size was 15 nodes at depth 6.

The pooled policy was not executed as a single live arm. Its process cost is
estimated from the shared fit/base policy and the separately measured R and
D controller-inclusive policy stages. This projection is 69.37 process-tree
CPU seconds on ARM64 versus 65.46 for A, a 5.97% increase. Child-only
projection is 67.16 versus 65.26 seconds. The corresponding x86 total-stage
projection is 28.46 versus 26.41 seconds, a 7.74% increase. A combined
implementation may share some parsing/controller work; no such saving is
claimed without measurement.

The pooled exact count is **136 on both architectures**, with identical
winner counts (82/95/42) and no ID whose selected policy changed. This is a
recount of the same frozen datasets and decisions, not 480 independent
observations and not an independent statistical confirmation.

## Separate near-grid negative control

The 48 disjoint `98000000`-series datasets had a deliberately perturbed
dyadic coefficient. The fit returned 46 expressions and refused 2. All 46
returned A/R/D/Z expressions were disproved against the actual perturbed
target; no arm selected an exact identity for the unperturbed dyadic law.
Every returned fit generated the nearest unperturbed-grid R proposal: 45
failed the training residual gate. One, ID `98000154`, passed the proposal
admission gate but had a worse training residual than the saved original, so
the strict-improvement selector retained the original. The result was not
rescued by an oracle. Each arm retained 45/48 all-split `1e-24` hits and
46/48 `1e-12` hits. No A identity or threshold hit was lost and no sampled or
boundary-invalid candidate was introduced. Small exterior MSE increases for
R occurred on IDs `98000079` and `98000153`; both remain far below `1e-24`.

This is one perturbation magnitude in noiseless data. It is not a general
robustness guarantee near coefficient-grid boundaries.

## Cross-host results and cost

The ARM fixture generator produced the same training-row hash for every
scheduled ID as the retained x86 run. Fit status agreed on all 240. One
returned fit string differed in final decimal digits. Across the four arms,
three selected strings differed (A, Z and D for ID `96000085`); R's snapped
string agreed. All 960 identity dispositions and all 960 numerical
assessment records were identical, including every per-split MSE and
bitwise-row count. The control panel likewise had matching training inputs,
fit statuses, identity dispositions and numerical assessments; two raw fit
strings and six selected strings differed only in coefficient text.

Environment: AArch64 Linux, GCC 13.3.0, Python 3.12.3, glibc 2.39. Both
fixtures used `-std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off
-fno-fast-math -Wall -Wextra -Wpedantic`; the public API configuration,
training sizes, limits, and per-fit six CPU-second cap were unchanged. The
largest observed child fit CPU was below 0.56 s on both panels.

| ARM stage | Parent process CPU | Reaped child CPU | Process-tree CPU | Elapsed |
|---|---:|---:|---:|---:|
| Primary train (240) | 4.565 s | 67.813 s | 72.378 s | 72.610 s |
| Primary score | 7.062 s | 7.307 s | 14.370 s | 13.908 s |
| Primary verify | 6.993 s | 7.332 s | 14.325 s | 13.859 s |
| Control train (48) | 1.085 s | 12.935 s | 14.020 s | 13.968 s |
| Control score | 1.739 s | 1.707 s | 3.447 s | 3.254 s |
| Control verify | 1.746 s | 1.771 s | 3.516 s | 3.320 s |
| **All six stages** | **23.191 s** | **98.867 s** | **122.057 s** | **120.919 s** |

A separate strict-flag rebuild measurement was 24.48 child CPU / 24.59
elapsed seconds for the primary fixture and 24.41 / 24.54 seconds for the
control fixture. Those were preparation measurements, not included in the
search-stage total. Compilation, tests, and analysis were all far below the
2,400 CPU-second / 3,600 elapsed-second assignment ceiling. No dataset was
retried or replaced. An initial runner invocation stopped before fitting
because its exclusive output directory had been created by the setup script;
the empty directory was preserved and the schedule then ran once at a fresh
path.

## Recommendation

The evidence supports a fresh, disjoint, preregistered confirmation of the
combined R+D coefficient-reconstruction policy. Freeze the exact R-then-D
candidate order, strict training-L2 tie rule, refusal handling, numerical
and mathematical endpoints, runtime ceiling and domain controls before
generating new IDs. Include a fresh near-grid panel in the primary protocol,
not as a post-hoc supplement. Compare the combined rule against A, R, and D
on paired fresh data; account for candidate-evaluation work and run the
combined policy live so its controller-inclusive CPU is measured directly.

This is a proposal for another synthetic engineering confirmation only. It
does not support production integration by itself. The method snaps fitted
constants to a bounded prior; it does not discover the nonlinear structure,
and finite training data can be consistent with neighboring laws. Preserve
abstention, report canonical real-function identity, interval
counterexamples, binary64 equality and held-out error separately.
