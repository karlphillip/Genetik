# Nonlinear refitting under a fixed post-search budget

## Decision

The archived four-trajectory result reproduces. In the fresh, frozen 40-trajectory development screen, the selective LM policy that keeps two operator-diverse starts and inserts a trainable argument scale (`SdivScale`) reached the joint training/interpolation `1e-12` threshold in 10/40 cases. It gained four cases over the matched random-diverse control (6/40), with no family-level loss, and gained seven over one-start selective LM (3/40). Its two-sided exact paired McNemar p-values are 0.125 and 0.015625 respectively. The random-control comparison is not statistically conclusive, and this is one exploratory screen with many arms; it does not justify production integration.

The preregistered numeric count and wider-range criteria pass. The log/radical outside-training-box-only median error is 18.4% worse than S1 and 5.7% worse than the random control, despite the overlapping wider-range median satisfying the frozen 10% guardrail. Thus the results support a follow-up confirmation with a non-overlapping domain-valid extrapolation criterion; they do not establish reliable out-of-domain improvement.

All 200 independently checked fresh candidate/control pairs were mathematically **disproved** by interval counterexamples. A threshold hit here means numerical agreement on the specified samples, not discovery or proof of the generating equation. No production algorithm/default was changed and no production PR is proposed.

## Reproduction gate and archived evidence

The supplied replay was run first against the pinned source and archive. Four `SdivScale` archived trajectories reached joint train/interpolation `1e-12`, and both expected LM1 singular stops reproduced. The Jetson median `SdivScale` refinement CPU was below C20, satisfying the task gate. Non-timing replay outputs and archived pair choices were checked. The separate retrospective pooled-D calculation chooses each trajectory's best unrefined expression by training score, then replays a D-trace prefix with a cap borrowed from C20. It produces 3/4 joint `1e-8` hits and 1/4 at `1e-12`; it is not a live deadline experiment and does not transfer omitted work or CPU credit.

On the archive, C20 had 0/4 joint `1e-12` hits (10,240 attempts, median ~232 ms); LM20 had 3/4 (1,675 attempts, ~208 ms); S1 had 3/4 (60 attempts, ~11 ms); and SdivScale had 4/4 (287 attempts, ~40 ms). These are four previously examined trajectories, not independent confirmation. The archived interval checker disproved all 56 recorded output expressions, including the four very accurate SdivScale outputs.

## Frozen fresh screen

The settings and seed list are in `PLAN.md`. There were 20 independently seeded datasets per family, 128 training rows, 256 new interpolation rows, and 256 widened-range rows per dataset. The widened set overlaps training; a separate subset contains only rows with at least one coordinate outside the training box. Training alone determines feature ranking, fits and winners. Candidate pairs are shared between all arms. Pair selection uses a top-32 individually ranked feature pool, all 496 unordered pairs, then eight training-ranked pair slots per generation. Missing/invalid slots remain in the denominator.

### Joint numerical recoveries

Counts are out of 20 per family; all listed arms have identical counts at joint MSE `<=1e-8` and `<=1e-12` in this screen.

| Policy | Log/radical | Exponential product | Total |
|---|---:|---:|---:|
| A unrefined | 0 | 0 | 0/40 |
| B20 prior coordinate | 0 | 0 | 0/40 |
| C20 stronger coordinate | 0 | 0 | 0/40 |
| LM20 | 5 | 0 | 5/40 |
| LM1 | 3 | 0 | 3/40 |
| LM2 | 5 | 0 | 5/40 |
| LM2scale | 5 | 3 | 8/40 |
| LMdiv | 5 | 0 | 5/40 |
| LMdivScale | 5 | 5 | 10/40 |
| CdivScale coordinate | 0 | 0 | 0/40 |
| S1 selective LM | 3 | 0 | 3/40 |
| S2 | 5 | 0 | 5/40 |
| S2scale | 5 | 3 | 8/40 |
| Sdiv | 5 | 0 | 5/40 |
| **SdivScale** | **5** | **5** | **10/40** |
| SrandDivScale | 3 | 3 | 6/40 |

At the primary equal per-trajectory CPU ceiling, SdivScale vs S1 is 7 wins, 0 losses, 33 ties (net +7; exact two-sided p=0.015625). By family: log/radical 2-0-18 (p=.5), exponential product 5-0-15 (p=.0625). SdivScale vs SrandDivScale is 4-0-36 (net +4; p=.125); each family is 2-0-18 (p=.5). Fixed-work counts agree. These sparse paired outcomes and multiple exploratory comparisons warrant uncertainty, not a broad superiority claim.

The matched control uses the same best start and a separate fixed RNG to select a second eligible candidate with a different unordered unary-root signature, the same parameter slots and scale insertion, and the same fit limits. The difference is only whether the second eligible structure is chosen by training rank or randomly. SdivScale's +4/40 versus this control exactly meets the exploratory count gate but not the evidence needed to establish an advantage reliably.

### Error, complexity, cost

For SdivScale, median (train / interpolation / overlapping wider-range) MSE was:

| Family | Train | Interpolation | Wider range | Median CPU | Median nodes/depth |
|---|---:|---:|---:|---:|---:|
| Log/radical | 5.52e-6 | 7.85e-6 | 1.58e-4 | 9.99 ms | 16 / 6 |
| Exponential product | 3.84e-4 | 6.00e-4 | 1.199e-2 | 27.96 ms | 17 / 6 |

For comparison, S1's wider-range medians were 1.475e-4 and 1.197e-2; SrandDivScale's were 1.581e-4 and 1.201e-2. SdivScale's ratios are 1.072 vs S1 and 1.000 vs random for log/radical, and 1.002 vs S1 and 0.999 vs random for exponential product. The log/radical comparison is near the frozen 10% boundary and within an exploratory sample.

For the stricter outside-box-only subset, SdivScale's median log/radical MSE was 3.037e-4, versus 2.566e-4 for S1 and 2.874e-4 for random. The exponential-product medians were 2.216e-2, 2.218e-2 and 2.215e-2 respectively. This diagnostic is not the frozen overlapping wider-range gate; it reveals the extrapolation limitation above.

The CPU allowance is a maximum, not a padding target. SdivScale completed well below the 91.8385 ms per-trajectory cap: medians were ~10 ms for log/radical and ~28 ms for exponential product. Fixed and CPU-capped SdivScale outputs matched because it completed before the cap. CPU-capped LM20 and C20 were truncated by completed-fit prefixes on some cases; their rows and unused allowance remain explicit. SdivScale averaged 58.1 loss attempts on log/radical and 123.5 on exponential product, 2 fitting starts, and 27.5 / 53.4 Jacobian evaluations. It inserted a unit-initialized trainable multiplier in an average of 1 / 1.6 terms where a literal-free term allowed it. Attempts do not price all LM work equally; CPU and Jacobian counts are reported independently.

Mechanism ablations suggest nonlinear argument scaling carries much of the observed gain: Sdiv without scale recovered 0/20 exponential products, while S2scale recovered 3/20 and SdivScale 5/20. Operator-diverse second-start selection appears to add cases over S1 on these data, but the matched-random comparison is inconclusive. Full LMdivScale had the same threshold count as SdivScale; selective parameter masking did not show an outcome-count advantage here. Coordinate arms did not reach either threshold.

Example SdivScale numerical fits are retained verbatim in `fresh/refit-chunks/all-refits.tsv`. One log/radical fit is:

```text
((0.47726426645700165 + (0.87199964084832282 * log((x0 + 1.0999999999978045)))) + (0.88708774901821785 * sqrt((1.1999999999626141 + x1)))
```

One exponential-product fit is:

```text
((3.0732532362041613e-08 + ((-0.56138277006741288) * sin((x2 * (-0.60651408055585376))))) + (0.60894320110404954 * exp(((x1 * x0) * 0.40297238515361067)))
```

They are close numerical fits; the interval witnesses show they are not exactly the generating real functions.

## Mathematical witness interpretation

The checker uses exact rational interval enclosures around binary64 literals and a bounded interval evaluation procedure for the supported elementary functions. It found a point/range separation for each of the 160 CPU-capped arm outputs (A, S1, SdivScale, random; 40 datasets each) and 40 deliberately wrong family-law controls. Status: 200 disproved, zero proved, zero unresolved. This establishes real-function inequality on the checked domains for those expressions. It does not characterize strict binary64 behavior at every input and does not mean all other untested arms were witnessed. Witness inputs/results are in `fresh/results/witness-*.jsonl`.

## Reproduction and accounting

See `README.md` for exact build/replay commands. Raw per-seed records, all pair slots, fit histories, witness results, and execution ledgers are retained. The supervised first fresh phase used 192.067512 process CPU seconds (including one failed 30-second unchunked refit attempt); four bounded chunks then used 34.573935 seconds; assessment/scoring/witness used 1.362587 seconds. A conservative 100-second debit covers prior archive replay, contract probes and pre-screen pilots not all supervised by the final wrapper. The resulting conservative CPU upper bound is 328.004 seconds, below 600. Summed elapsed child time plus that same conservative reserve is 330.568 seconds, below 1,200. Compilation is excluded as authorized. The failed child, its 30.000382 CPU seconds, and all final chunks remain recorded; it was not hidden or rerun as an extra dataset.

## Recommendation

Do not integrate this refit policy from this exploratory screen. A narrowly preregistered follow-up should compare SdivScale, S1 and the matched random control on fresh datasets, retaining the same shared candidates and CPU policy but using a non-overlapping domain-valid assessment as a separate primary/guardrail measure. It should test whether the small pair-selection advantage over random repeats and whether argument scaling continues to help without increasing outside-box error. Keep equation identity judged by proof/counterexample methods, not a numerical threshold.
