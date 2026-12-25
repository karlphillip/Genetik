# Nonlinear domain and candidate-selection replay: results

## Decision

This was an offline replay of the same 72 archived datasets and proposal traces, not a new evolutionary campaign. The baseline reproduces exactly. All 576 scheduled screen/refit calls completed and passed the six-second per-arm/data qualification ceiling. No output was missing.

P, the product-wrapper arm, improves the primary hit count by five over A (65/72 versus 60/72) and returns valid expressions at all configured boundary probes (72/72 versus 68/72). It nevertheless fails the frozen continuation gate because it loses four of A's 60 boundary-qualified 1e-12 cases. Its paired primary gain over A is 9 wins and 4 losses, exact two-sided sign p = 0.2668457. P is not significantly better than either D (7/4, p = 0.548828) or R (5/3, p = 0.726563) on this reused sample. No new confirmation or production integration is recommended.

## What was checked

The independent archive reconciliation reproduced the supplied README audit byte-for-byte, including 360 supplemental interval-witness dispositions: 216 full-pool refits disproved, 71 ordinary winners disproved, one ordinary winner unresolved, and 72 original controls disproved. The audit's five manual derivations were retained. All 108 original log/radical refit witnesses fall outside the wider assessment box; supplemental witnesses still counterexample all 216 refit winners, all 72 executed controls and 71 ordinary winners, leaving one ordinary winner unresolved.

The comparison had five arms:

- **A:** fresh full-pool screen and gradient refit at gradient tolerance 1e-14.
- **D:** A's screen plus training-only boundary validity guard.
- **T:** D plus argument-tree/variable structural diversity for the second fit.
- **P:** D plus `sin`, `cos`, and `exp` of every unordered pairwise variable product.
- **R:** D plus the same count of random add/subtract/multiply wrapped terms.

All used the frozen 20 generations × 46 recorded offspring, at most eight retained pairs per generation, two SdivScale starts, 128 loss attempts per fit, identical coefficient/bounds/solver settings, and training-only screening/selection. A/D/T shared A screen outputs; P and R had separate screens. A/P/R order and A/D/T refit order cycled as specified in `PLAN.md`. The scorer, boundary checker and interval witness ran only after winners were frozen.

A's pair-slot files and both fitted starts/history matched the pinned archive on all 72 datasets. All five arms returned 72 candidates, with 144 refit starts per arm. Every start used 1–128 loss attempts. There were 216 screens and 360 fitting calls; all returned success. The run did not read or use target family shape, held-out scores, boundary checks, or target coefficients for candidate selection.

## Numerical outcomes

Primary hit means training, interpolation and wide-domain MSE each ≤ 1e-24 and every configured boundary probe is valid. `raw 1e-12` applies the three MSE thresholds without boundary qualification; `qualified 1e-12` includes boundary validity. These are numerical criteria, not symbolic identity claims.

| Family (n) | Arm | Primary 1e-24 | Raw 1e-12 | Qualified 1e-12 | Boundary-invalid | Median train MSE | Median interpolation MSE | Median wide MSE | Median nodes/depth |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Log/radical (36) | A | 35 | 35 | 35 | 0 | 7.86e-32 | 8.32e-32 | 1.40e-31 | 15 / 6 |
|  | D | 35 | 35 | 35 | 0 | 7.86e-32 | 8.32e-32 | 1.40e-31 | 15 / 6 |
|  | T | 35 | 35 | 35 | 0 | 7.32e-32 | 7.93e-32 | 1.40e-31 | 15 / 6 |
|  | P | 35 | 35 | 35 | 0 | 7.86e-32 | 8.32e-32 | 1.40e-31 | 15 / 6 |
|  | R | 35 | 35 | 35 | 0 | 7.86e-32 | 8.32e-32 | 1.40e-31 | 15 / 6 |
| Exponential product (36) | A | 25 | 27 | 25 | 4 | 4.63e-30 | 4.41e-30 | 2.76e-27 | 17 / 6 |
|  | D | 27 | 27 | 27 | 0 | 4.63e-30 | 4.41e-30 | 1.82e-27 | 17 / 6 |
|  | T | 20 | 20 | 20 | 0 | 4.33e-29 | 4.50e-29 | 7.53e-26 | 17 / 6 |
|  | P | 30 | 31 | 31 | 0 | 4.66e-30 | 8.64e-30 | 1.82e-27 | 17 / 6 |
|  | R | 28 | 28 | 28 | 0 | 4.55e-30 | 5.15e-30 | 1.57e-27 | 17 / 6 |
| Pooled (72) | A | 60 | 62 | 60 | 4 | 4.34e-31 | 7.75e-31 | 4.16e-29 | 17 / 6 |
|  | D | 62 | 62 | 62 | 0 | 4.34e-31 | 7.75e-31 | 4.16e-29 | 17 / 6 |
|  | T | 55 | 55 | 55 | 0 | 4.34e-31 | 4.83e-31 | 3.96e-29 | 17 / 6 |
|  | P | 65 | 66 | 66 | 0 | 2.78e-31 | 5.20e-31 | 1.43e-29 | 17 / 6 |
|  | R | 63 | 63 | 63 | 0 | 3.73e-31 | 5.20e-31 | 2.19e-29 | 17 / 6 |

P's numerical benefit is confined to the exponential-product family; every arm ties at 35/36 on log/radical. P's median expression size did not change from A (17 nodes, depth 6 pooled), though P's maximum was 23 nodes and depth 8, compared with A's 21 nodes and depth 8. This does not establish semantic identity. The restricted target-form recognizer marks 31 P exponential-product winners versus 25 for A, but it is a shape diagnostic, not an equivalence proof.

Every new winner in every arm has an interval counterexample on the declared witness box: 360/360 are disproved; none are proven. The one-sided checker can return unresolved and cannot prove identity. The strict floating-point behavior is distinct from real-function identity.

### Paired primary comparisons

The table is wins/losses/ties for the left arm versus the right arm, counting a pair as a tie when both either pass or fail the primary definition. Exact two-sided sign tests condition on non-ties. These are descriptive on reused, selected diagnostic datasets; no multiple-comparison or fresh-sample inference is claimed.

| Comparison | Log/radical | Exponential product | Pooled | Pooled exact p |
|---|---:|---:|---:|---:|
| D vs A | 0/0/36 | 2/0/34 | 2/0/70 | 0.5 |
| T vs D | 0/0/36 | 1/8/27 | 1/8/63 | 0.0390625 |
| P vs D | 0/0/36 | 7/4/25 | 7/4/61 | 0.548828 |
| R vs D | 0/0/36 | 2/1/33 | 2/1/69 | 1.0 |
| P vs R | 0/0/36 | 5/3/28 | 5/3/64 | 0.726563 |
| P vs A (supplemental) | 0/0/36 | 9/4/23 | 9/4/59 | 0.266846 |

T's negative result is large on exponential products (20/36 versus 27/36 for D); it is not evidence that tree diversity generally harms search, but is a warning that choosing the second fit by this argument-tree key displaced useful candidates in this data. No post hoc combined arm was evaluated.

## The three diagnostic case groups

### Seven missing-product datasets

The diagnostic set is `31418002, 31418010, 31418012, 31418017, 31418022, 31418025, 31418029`. P inserted the three wrappers around every unordered variable product on every exponential-product dataset (36/36). It achieved primary hits on five of these seven: `31418010`, `31418012`, `31418017`, `31418022`, and `31418029`. `31418002` passed the looser 1e-12 MSE criterion but not 1e-24; `31418025` remained a miss. A, D and T had no primary hit in this group; R had one (`31418010`). R happened to generate the x0*x1 multiplication wrapper on 13/36 datasets, so this is not a fully random/no-product control. P and R appended the same number of raw proposal rows (6,480 each in the exponential family, 8,640 each overall); their distinct valid feature/pair pools differed slightly.

### Five previously available but missed fitting opportunities

For `31417018`, `31418013`, `31418015`, `31418021`, and `31418023`, P recovered four (`31418013`, `31418015`, `31418021`, `31418023`); D and T each recovered two, R recovered three, and A recovered none. P still missed `31417018`. These are numerical outcomes, not proof that the returned equations are correct.

### Four A boundary-invalid winners

For `31418010`, `31418013`, `31418021`, `31418029`, all D/T/P/R winners passed the finite boundary probes. P obtained the primary threshold on all four, R on three, D on two, and T on one. Therefore the guard addresses observed boundary-invalid winners, but the result is finite-probe validity only—not proof that the whole mathematical domain is valid. D's conservative validity filter can avoid invalid outputs while still failing to recover accurate coefficients/structures in two cases.

## Candidate-selection mechanism and baseline losses

P's added wrappers change the feature pool before the top-eight pair ranking. Since each dataset still sends only two starts to the refitter, the added candidates can displace an original pair. P loses A-qualified 1e-12 hits on `31418016`, `31418030`, `31418032`, and `31418036`. For each, the A second start reached tiny residual (between roughly 1e-29 and 1e-32 MSE), while P's two chosen starts both stopped around 1e-5–1e-7 residual. R retained all four A hits; P's changes to ranking, not merely the existence of generated structures, are the immediate mechanism recorded here.

This supports a narrow next experiment: preserve the baseline top-ranked fit starts and allocate only explicitly reserved additional slots to a domain-valid product proposal. Compare against an equal-cost random reserved-slot control. Freeze slot allocation before a fresh dataset schedule. Do not silently enlarge the fit budget, and report whether product candidates add value without displacing baseline successes.

## Costs and resource use

The runner executed exactly 216 screens and 360 refit drivers. Actual new child process-tree CPU was 380.765236 s; summed child elapsed was 382.845315 s; the outer runner elapsed was 384.184282 s. The separate pre-run archive reconciliation used 8.620 CPU seconds (8.034 user + 0.586 system); native/domain/witness scoring used 1.864 child CPU seconds. Analysis and harness checks were small additional offline work. Numerical work remained below the 720 CPU-second and 1,200 elapsed-second allowance. Compilation/source preparation were separate.

All complete per-arm charges include the original archived trace CPU plus each arm's screen and fit, and charge the shared A screen to A/D/T as specified:

| Arm | Charged CPU (s) | Charged elapsed (s) | Median CPU/data (s) | Max CPU/data (s) | Loss attempts |
|---|---:|---:|---:|---:|---:|
| A | 164.561 | 167.443 | 2.129 | 4.391 | 6,483 |
| D | 164.651 | 167.522 | 2.129 | 4.390 | 6,742 |
| T | 164.577 | 167.463 | 2.132 | 4.390 | 6,214 |
| P | 164.736 | 167.627 | 2.130 | 4.382 | 5,258 |
| R | 165.033 | 167.944 | 2.129 | 4.402 | 6,182 |

The arm totals are comparative charges and intentionally repeat the shared original trace and shared A-screen costs; do not sum them to estimate physical CPU consumption. Actual executed screen CPU was A 122.384 s, P 122.750 s, R 122.812 s. Actual fit-driver CPU was A 2.572 s, D 2.662 s, T 2.588 s, P 2.382 s, R 2.616 s. The archived trace CPU total is 39.605 s and was not re-executed.

A screen examined 173,595 valid features and 12,565,015 possible pairs, ran 126,643 QR solves / 320,822,793 QR work units, and evaluated 14,826,758 feature rows. P had 180,850 valid features, 13,578,571 possible pairs, 126,808 QR solves / 321,244,533 work units, and 14,847,878 feature-row evaluations. Its pair count rose by 8.1% but its accumulated QR work rose about 0.13%; max single-generation pair-vector accounting rose from 1,839,264 to 1,896,072 bytes. This replay only concerns these two- and three-variable archived cases.

## Controls, limitations and interpretation

The existing wrong exponential control (replace `exp(z)` with `1+z`) has median train/interpolation/wide MSE `1.037e-5 / 9.373e-6 / 1.698e-3`, and all 36 are interval-disproved. The unshifted affine log/radical control `a*x0+b*x1+c` has medians `0.088674 / 0.084928 / 0.12255`, and all 36 are disproved. The separate shifted affine control remains in the archived score set. Controls never enter selection.

These are reused, historically examined datasets and a bounded offline selection probe. They cannot establish generalization or autonomous symbolic discovery. Boundary checks cover only configured points. An interval counterexample disproves a proposed identity on its box; an unresolved witness says nothing affirmative. The runner scored frozen outputs only and used no reference equations, coefficients, assessment data or target-family tests to select candidates.
