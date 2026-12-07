# PR #110: corrected partial-structure analysis (revision 04)

## Scope and preservation

This revision reanalyzes the six archived captures only. It performed zero target searches, zero fits, and zero writes to the live ledger. Revision 03, the frozen package, all six capture sets, and the seven completed receipts are preserved unchanged. The existing supervisor measurements in revision 03 are reused without rerunning that synthetic experiment.

The formal campaign result is unchanged: six supervisor terminations, zero candidate exports, and no campaign verifier, scorer, or aggregator result. The six target slots remain failed; their original charges remain intact.

## Matching and ordering rules

The frozen target components come from the published laws:

- I.13.12: `x4*x0*x1*(1/x3 - 1/x2)`
- I.12.11: `x0*(x1 + x2*x3*sin(x4))`

A component is an **exact subtree match** only when symbolic rational cancellation of the captured subtree equals the frozen constituent and every divisor in that original subtree is certified nonzero over the frozen source box `[1,5]^5`. This admits simplified equivalents such as `x2/(x2*x3) = 1/x3`; it does not erase the divisor check on the captured form. No captured algebraically matching subtree was rejected by the source-divisor check in these six captures. The machine-readable component label `outer_x0` means the exact leaf `x0` occurred somewhere; by itself it does not claim that `x0` occupied the outer multiplicative position.

The report keeps **loose structural shapes** separate. They indicate AST factor or arrangement patterns and do not count as exact components. For example, a reversed inverse difference or a product carrying extra factors can be shape-like without matching the ordered frozen constituent.

Trace and snapshot records are merged by their recorded `elapsed_seconds`. Ties sort trace-before, trace-after, snapshot candidates, then snapshot leader; sequence, generation, and candidate index break remaining ties. The regression for I.13.12 seed 202612061 confirms trace sequence 300 at 2.887106 s precedes generation-2 snapshot at 3.807630 s.

## Exact components and earliest support

The record identifiers below refer to the before-fit trace equation unless stated otherwise. The machine-readable file gives the complete equation, elapsed timestamp, generation, status, exact matched subtree, all component co-occurrences, and loose-shape evidence for each reported record.

| Law | Seed | Exact components appearing anywhere | Earliest supporting records |
|---|---:|---|---|
| I.13.12 | 202612061 | prefactor `x4*x0*x1`; reciprocal `1/x3` | prefactor: trace seq 300 / gen 2, 2.887106 s; `1/x3`: trace seq 457 / gen 3, 4.790546 s |
| I.13.12 | 202612062 | reciprocal `1/x2`; reciprocal `1/x3` | `1/x3`: trace seq 1854 / gen 14, 30.428081 s; `1/x2`: trace seq 2114 / gen 16, 35.517335 s |
| I.13.12 | 202612063 | reciprocal `1/x2` | trace seq 1617 / gen 12, 18.396641 s |
| I.12.11 | 202612061 | `x0`; `x1`; `sin(x4)` | `x0` and `sin(x4)`: trace seq 1 / gen 0, 0.006141 s; `x1`: trace seq 2 / gen 0, 0.006207 s |
| I.12.11 | 202612062 | `x0`; `x1`; `sin(x4)`; product `x2*x3*sin(x4)` | `x0`: trace seq 0 / gen 0, 0.006254 s; `x1`: seq 2 / gen 0, 0.007007 s; `sin(x4)`: seq 8 / gen 0, 0.103232 s; product: seq 1881 / gen 14, 18.007744 s |
| I.12.11 | 202612063 | `x0`; `x1`; `sin(x4)` | `x0`: trace seq 1 / gen 0, 0.005541 s; `x1`: seq 2 / gen 0, 0.005637 s; `sin(x4)`: seq 3 / gen 0, 0.009571 s |

No capture contained the ordered I.13.12 inverse difference or the I.12.11 sum `x1 + x2*x3*sin(x4)` as an exact subtree. These are observed absences in the captured prefixes; they do not establish absence after capture termination.

## Components together in one expression

- **I.13.12:** no expression in the captured records contained two or more exact target components together. Reciprocal or prefactor evidence appeared in separate equations.
- **I.12.11, seed 202612061:** `x0`, `sin(x4)`, and `x1` co-occurred in one expression at trace seq 552 / gen 4 (4.114527 s). The earliest pair `x0` + `sin(x4)` was seq 1 (0.006141 s).
- **I.12.11, seed 202612062:** `x0`, `sin(x4)`, and `x1` co-occurred at seq 45 / gen 0 (0.363554 s). Later, `x0`, `sin(x4)`, and the exact `x2*x3*sin(x4)` product co-occurred at seq 1881 / gen 14 (18.007744 s). The complete additive body was not present.
- **I.12.11, seed 202612063:** `x0`, `sin(x4)`, and `x1` co-occurred at seq 146 / gen 1 (0.927607 s).

The I.12.11 seed 202612062 trace does contain `sin(x4)`: its earliest exact occurrence is trace sequence 8, not merely a loose sine-related shape. The exact product `x2*x3*sin(x4)` appears later at sequence 1881. The archived equation at sequence 1881 is `sin(((x3 * x2) * sin(x4))) + (x0 + 7.9999999999936451)`: its product subtree matches the component, while the outer sine means it is not the target additive body.

## Whole-law and accuracy findings

The frozen accurate-candidate rule remains training normalized RMSE `<= 1e-3`. For each of the six slots, the saved captures contain **0 accurate candidates** and **0 verified whole-law accurate candidates** under that rule. The latest committed snapshot leader in each slot is symbolically **disproved** against its frozen whole law. These results are not inconclusive checks; the exact comparator returned a counterexample for each displayed leader.

The formal exports are absent, so there is no final selected candidate to score. Revision 03 retains the diagnostic snapshot training and held-out scores; these are not campaign outcomes. The full capture tails and trace dropped-record counts remain **unknown** because the supervisor terminated without a terminal capture counter. Each saved trace prefix and snapshot-generation prefix is contiguous through its last recorded item.

## Reproduction and evidence

Run from the repository root:

```sh
python3 -m unittest research/missed_law_search_diagnosis_20261206/revision_04/source/test_component_analysis.py -v
python3 research/missed_law_search_diagnosis_20261206/revision_04/source/component_analysis.py
```

Seven offline regressions cover both frozen formulas, simplified subtrees with safe and unsafe original divisors (including a singular factor that cancels algebraically), archived reciprocal forms, reversed inverse difference, a product with an extra factor, deterministic equal-time ordering, and the seed-061 trace-300 versus generation-2 snapshot ordering.

`outputs/component-results.json` is the machine-readable result. `EVIDENCE.SHA256` binds the seven receipts, all six archived trace/snapshot/commit/latest capture files, the frozen scoring source, the analysis and regression code, revision-03 corrected findings, and this report. Revision 03 and its prior checksum manifest remain unchanged.
