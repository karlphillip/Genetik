# PR #110: complete six-capture component regeneration (revision 04 update)

## Scope and preservation

This revision reanalyzes the six archived captures only. It performed zero target searches, zero fits, and zero writes to the live ledger. Revision 03, the frozen package, all six capture sets, and the seven completed receipts are preserved unchanged. The existing supervisor measurements in revision 03 are reused without rerunning that synthetic experiment. The historical revision-03 measurement script remains byte-identical; its evidence manifest verifies at commit `9fa418d5a7bc6d438c312ca4f848d3e521e1d4b1`. Revision 04 supplies a corrected reproduction script because the original reused static output paths.

The formal campaign result is unchanged: six supervisor terminations, zero candidate exports, and no campaign verifier, scorer, or aggregator result. The six target slots remain failed; their original charges remain intact.

## Matching and ordering rules

The frozen target components come from the published laws:

- I.13.12: `x4*x0*x1*(1/x3 - 1/x2)`
- I.12.11: `x0*(x1 + x2*x3*sin(x4))`

A component is an **exact subtree match** only when exact rational cancellation of the captured subtree yields the frozen constituent and every divisor in that original subtree is certified nonzero over the frozen source box `[1,5]^5`. The matcher treats the sine calls that remain after SymPy normalizes an expression as formal atoms. The rational witness preserves exact rational values and the sign of a normalized sine atom. Other reduced forms defer to symbolic comparison. It admits simplified equivalents such as `x2/(x2*x3) = 1/x3` and `x1/(x2*x1) = 1/x2`; it does not erase the divisor check on the captured form. The only source-level skip is a required variable absent from that subtree. For every remaining comparison, a nonzero exact rational witness can prove inequality; when it does not, exact rational cancellation still runs, including for equations with no division and for equations containing sine terms that cancel. Repeated subtree comparisons are cached. No captured algebraically matching subtree was rejected by the source-divisor check in these six captures. The machine-readable component label `outer_x0` means the exact leaf `x0` occurred somewhere; by itself it does not claim that `x0` occupied the outer multiplicative position.

The report keeps **loose structural shapes** separate. They indicate AST factor or arrangement patterns and do not count as exact components. For example, a reversed inverse difference or a product carrying extra factors can be shape-like without matching the ordered frozen constituent.

Trace and snapshot records are merged by their recorded `elapsed_seconds`. Ties sort trace-before, trace-after, snapshot candidates, then snapshot leader; sequence, generation, and candidate index break remaining ties. The regression for I.13.12 seed 202612061 confirms trace sequence 300 at 2.887106 s precedes generation-2 snapshot at 3.807630 s.

## Exact components and earliest support

The record identifiers below refer to the before-fit trace equation unless stated otherwise. The machine-readable file gives the complete equation, elapsed timestamp, generation, status, exact matched subtree, all component co-occurrences, and loose-shape evidence for each reported record.

| Law | Seed | Exact components appearing anywhere | Earliest supporting records |
|---|---:|---|---|
| I.13.12 | 202612061 | prefactor `x4*x0*x1`; reciprocal `1/x3`; reciprocal `1/x2` | prefactor: trace seq 300 / gen 2, 2.887106 s; `1/x3`: trace seq 457 / gen 3, 4.790546 s; `1/x2`: before-fit trace seq 3617 / gen 28, 40.567514 s |
| I.13.12 | 202612062 | reciprocal `1/x2`; reciprocal `1/x3` | `1/x3`: trace seq 1854 / gen 14, 30.428081 s; `1/x2`: trace seq 2114 / gen 16, 35.517335 s |
| I.13.12 | 202612063 | reciprocal `1/x3`; reciprocal `1/x2` | `1/x3`: before-fit trace seq 294 / gen 2, 1.858367 s; `1/x2`: trace seq 1617 / gen 12, 18.396641 s |
| I.12.11 | 202612061 | `x0`; `x1`; `sin(x4)` | `x0` and `sin(x4)`: trace seq 1 / gen 0, 0.006141 s; `x1`: trace seq 2 / gen 0, 0.006207 s |
| I.12.11 | 202612062 | `x0`; `x1`; `sin(x4)`; product `x2*x3*sin(x4)` | `x0`: trace seq 0 / gen 0, 0.006254 s; `x1`: seq 2 / gen 0, 0.007007 s; `sin(x4)`: seq 8 / gen 0, 0.103232 s; product: seq 1881 / gen 14, 18.007744 s |
| I.12.11 | 202612063 | `x0`; `x1`; `sin(x4)` | `x0`: trace seq 1 / gen 0, 0.005541 s; `x1`: seq 2 / gen 0, 0.005637 s; `sin(x4)`: seq 3 / gen 0, 0.009571 s |

The corrected scan confirms the earliest before-fit trace sequences for I.13.12 reciprocals are `1/x3` / `1/x2`: seed 061 **457 / 3617**, seed 062 **1854 / 2114**, seed 063 **294 / 1617**. The previously missed subtrees are `x1 / (x2 * x1)` at seed 061 sequence 3617 and `x4 / x3 / x4` at seed 063 sequence 294. Their original source divisors are valid on the frozen domain. No capture contained the ordered I.13.12 inverse difference or the I.12.11 sum `x1 + x2*x3*sin(x4)` as an exact subtree. These are observed absences in the captured prefixes; they do not establish absence after capture termination.

## Components together in one expression

- **I.13.12:** no expression in the captured records contained two or more exact target components together. Reciprocal or prefactor evidence appeared in separate equations.
- **I.12.11, seed 202612061:** `x0`, `sin(x4)`, and `x1` co-occurred in one expression at trace seq 552 / gen 4 (4.114527 s). The earliest pair `x0` + `sin(x4)` was seq 1 (0.006141 s).
- **I.12.11, seed 202612062:** `x0`, `sin(x4)`, and `x1` co-occurred at seq 45 / gen 0 (0.363554 s). Later, `x0`, `sin(x4)`, and the exact `x2*x3*sin(x4)` product co-occurred at seq 1881 / gen 14 (18.007744 s). The complete additive body was not present.
- **I.12.11, seed 202612063:** `x0`, `sin(x4)`, and `x1` co-occurred at seq 146 / gen 1 (0.927607 s).

The I.12.11 seed 202612062 trace does contain `sin(x4)`: its earliest exact occurrence is trace sequence 8, not merely a loose sine-related shape. The exact product `x2*x3*sin(x4)` appears later at sequence 1881. The archived equation at sequence 1881 is `sin(((x3 * x2) * sin(x4))) + (x0 + 7.9999999999936451)`: its product subtree matches the component, while the outer sine means it is not the target additive body. In the generated I.12.11 seed 202612061 record at sequence 552, the matcher records `x0 * x1 / x0` as the exact supporting subtree for `x1`, even though the full expression contains sine terms and divisions.

## Whole-law and accuracy findings

The frozen accurate-candidate rule remains training normalized RMSE `<= 1e-3`. For each of the six slots, the saved captures contain **0 accurate candidates** and **0 verified whole-law accurate candidates** under that rule. The latest committed snapshot leader in each slot is symbolically **disproved** against its frozen whole law. These results are not inconclusive checks; the exact comparator returned a counterexample for each displayed leader.

The formal exports are absent, so there is no final selected candidate to score. Revision 03 retains the diagnostic snapshot training and held-out scores; these are not campaign outcomes. The full capture tails and trace dropped-record counts remain **unknown** because the supervisor terminated without a terminal capture counter. Each saved trace prefix and snapshot-generation prefix is contiguous through its last recorded item.

## Reproduction and evidence

The normal analysis CLI now rebuilds all six records from their archived `trace.jsonl` and `snapshots.jsonl` inputs. It does not read either revision-04 `component-results` file; the prior baseline remains separately preserved as `outputs/component-results.baseline.json` for comparison. A standalone CLI run succeeded with both revision-04 result files absent and recreated `outputs/component-results.json`. A second full CLI run reproduced the output byte for byte (SHA-256 `f54dfd3d5d5d020e9f53d1a2c044a7d768342f9840b7a0b85d9c90c9633e2327`). The generated sequence-552 record retains the cancelled `x1` support noted above.

Compared with the prior six records, all six component sets, earliest supporting record IDs, co-occurrence record IDs, capture coverage, and formal outcome counts are unchanged. The detailed sequence-552 co-occurrence evidence now identifies `x0 * x1 / x0` as an `x1` support subtree (and still records the literal `x1` leaf). The new JSON contains complete per-observation matches for all six trace/snapshot capture sets.

Run from the repository root:

```sh
python3 -m unittest research/missed_law_search_diagnosis_20261206/revision_04/source/test_component_analysis.py -v
python3 research/missed_law_search_diagnosis_20261206/revision_04/source/component_analysis.py
python3 -B -m unittest research/missed_law_search_diagnosis_20261206/revision_04/source/test_measure_supervisor_isolation.py -v
python3 -B tests/test_charged_preflight.py -v
```

Fourteen offline regressions cover both frozen formulas, simplified subtrees with safe and unsafe original divisors (including a singular factor that cancels algebraically), archived reciprocal forms, sine cancellation, agreement between the witness and symbolic comparison when SymPy simplifies a sine call, a check that unresolved no-division and sine-containing comparisons reach exact cancellation, reversed inverse difference, a product with an extra factor, deterministic equal-time ordering, the seed-061 trace-300 versus generation-2 snapshot ordering, both archived false negatives at the reviewed baseline `8367e052`, the sequence-552 `x1` support, and the six-slot earliest reciprocal sequence table. The generator reads every archived trace phase and snapshot candidate/leader for all six slots and writes all six component records without consulting the prior result files; it performs no search or ledger operation. The corrected supervisor reproduction is `source/measure_supervisor.py`; it rejects output roots inside the archived study, allocates a unique directory for every invocation, and derives candidate, trace, and snapshot counts only from that directory. Its disposable regression leaves outputs in a first invocation and confirms a second invocation that fails before writing reports no candidate and zero records, without changing the first outputs. The historical supervisor experiment was not rerun. Two measurement-isolation regressions and all seven charged-continuation CLI tests pass. The latter include intact retry, concurrent admission, and interrupted-cache recovery plus three package-corruption refusals that preserve ledger state and event history.

`outputs/component-results.json` is the machine-readable result; `outputs/component-results.baseline.json` preserves the reviewed revision-04 input to this correction. `EVIDENCE.SHA256` binds the seven receipts, all six archived trace/snapshot/commit/latest capture files, the frozen scoring source, the analysis and regression code, revision-03 corrected findings, and this report. Revision 03 and its prior checksum manifest remain unchanged.


The charged-admission retry now validates the destination frozen package with the existing frozen-package reader before success or ledger-cache repair. Disposable CLI tests cover missing `program.json`, changed protocol bytes, and a bad checksum marker; each refusal preserves both ledger state and event history. Existing successful retry and interrupted-cache recovery tests remain. No live ledger was read or written for these tests.
