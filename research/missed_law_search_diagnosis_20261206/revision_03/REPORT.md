# PR #110 missed-law diagnosis: corrected capture analysis

## Scope and preservation

This revision reanalyzes the six existing target captures and diagnoses the bounded-supervisor failure using disposable synthetic inputs. It performs no target search, fit, retry, or campaign postprocessing. All six target receipts and the original failed preflight receipt remain byte-for-byte unchanged; their charges are unchanged. The frozen plan, predecessor evidence, revision 02, and the initial report are preserved. This revision adds the corrected analysis, synthetic supervisor measurements, report, and evidence checksum manifest.

## Correct target formulas and comparator audit

The saved equations in the earlier per-law prose were copied from the committed snapshot leaders. However, the saved revisions contain no executable whole-law or subtree analysis that produced those prior prose conclusions. The initial report explicitly recorded that symbolic and subtree assessment had not been run. Therefore, no incorrect formula was supplied to an earlier saved comparator: there was no earlier comparator artifact to rerun or correct. The original analysis artifacts are retained unchanged; this revision supplies the missing comparison.

The corrected analysis imports `TARGETS`, `symbolic_status`, `interval`, and `count_nodes` from `research/pmlb_external_discovery_20261206/source/score_frozen_results.py` and uses its published PMLB mapping and rules:

* I.13.12: `x4*x0*x1*(1/x3 - 1/x2)`
* I.12.11: `x0*(x1 + x2*x3*sin(x4))`

The formulas independently reproduce both frozen training and held-out labels to floating-point rounding: the four RMSE values are between `2.9e-15` and `9.5e-15` over the pinned 512/2,048 rows. Training and held-out CSV hashes match the frozen plan.

Whole-law equivalence uses the benchmark script's SymPy `symbolic_status` comparator. A reported `disproved` status is based on its concrete exact-rational counterexample; `proved` requires symbolic cancellation to zero. A whole-law candidate is only eligible if every source divisor is certified nonzero over the original `[1,5]^5` domain by the benchmark's conservative interval checker. The original accurate-candidate rule is training normalized RMSE `<= 1e-3`; normalized RMSE uses `max(1, RMS(training y))`. The final selected winner cannot be established because the six formal runner exports are missing.

Subtree reporting checks exact symbolic subtree presence for the predeclared law components shown in the score file. “Strongest partial” chooses the saved trace or snapshot expression with the most of those exact components; ties choose the earliest captured observation. This is a descriptive structural scan, not a new search and not a candidate-selection rule.

## Corrected six-slot scorecard

Scores below are diagnostics of the latest committed snapshot leader, not formal campaign scores or winners. Held-out rows were used only after the target runs had terminated. Nodes are from the benchmark scorer's expression-size counter. All normalized errors use the frozen training-label scale.

| Task | Seed | Capture end | Snapshot leader generation | Training MSE (recorded / recomputed) | Training nRMSE | Held-out nRMSE | Nodes | Source divisors | Whole-law comparator |
|---|---:|---|---:|---:|---:|---:|---:|---|---|
| I.13.12 | 202612061 | trace seq 4484; snapshot gen 34 | 34 | 19.8756664632 / 19.8756664632 | 0.466930 | 0.491843 | 15 | uncertain | disproved |
| I.13.12 | 202612062 | trace seq 3154; snapshot gen 23 | 23 | 35.1054314750 / 35.1054314750 | 0.620553 | 0.590998 | 16 | valid | disproved |
| I.13.12 | 202612063 | trace seq 3476; snapshot gen 26 | 26 | 26.7204600774 / 26.7204600774 | 0.541394 | 0.531751 | 24 | uncertain | disproved |
| I.12.11 | 202612061 | trace seq 4592; snapshot gen 34 | 34 | 75.0937161350 / 75.0937161350 | 0.293221 | 0.298096 | 25 | valid | disproved |
| I.12.11 | 202612062 | trace seq 5268; snapshot gen 40 | 40 | 60.6900000209 / 60.6900000209 | 0.263604 | 0.279915 | 24 | valid | disproved |
| I.12.11 | 202612063 | trace seq 4522; snapshot gen 34 | 34 | 59.8803314565 / 59.8803314565 | 0.261840 | 0.261618 | 24 | valid | disproved |

The recomputed snapshot training MSE agrees with the snapshot's stored value within floating-point rounding. No captured valid observation met training nRMSE `<= 1e-3`; the lowest recorded training MSE per slot was respectively `19.8757`, `35.1054`, `26.7205`, `75.0937`, `60.6900`, and `59.8803`. Since the verified reference itself has near-zero error on these rows, this excludes an accurate eligible whole-law observation in the captured records. The comparator also disproves each displayed snapshot leader against the corrected target. There is no inconclusive symbolic result for these six leaders. The domain check is inconclusive for I.13.12 seeds 061 and 063 because their interval expressions cannot certify all source divisors; the other four leaders pass the conservative divisor check.

### Snapshot leader equations

**I.13.12, seed 202612061, generation 34**

```text
(x1 / (x3 / ((((x2 - x3) * (x2 - 6.1901017575286579)) * (-1.2297830487216967)) + (-0.28455132170880409))))
```

**I.13.12, seed 202612062, generation 23**

```text
((x2 + (0.20478346113406637 - x3)) * ((7.999999999977554 / x2) + ((-1.4584445279430422) * sin((x3 - 2.9146990517709765)))))
```

**I.13.12, seed 202612063, generation 26**

```text
((x2 - ((x3 - x2) * x3)) / (x3 / (((x2 * (-0.83096497893868848)) + (0.99109558849152624 * (x1 + x0))) + sin(((-3.7954070842442036) / x3)))))
```

**I.12.11, seed 202612061, generation 34**

```text
(((((-0.9265233680954712) * x4) + (((x3 + x2) * sin(x4)) + (x1 + 2.4996732600708307))) + (sin(x4) + sin((sin(x4) + (-5.8317525541677906))))) * x0)
```

**I.12.11, seed 202612062, generation 40**

```text
(((7.0013744062155014 / (x1 / x2)) + (x0 - 2.2825411718714577)) * ((x1 * ((-3.5194558338829394) + x4)) * (sin((-6.4985141467899785)) * ((x0 + (-2.4793074553876333)) + x3))))
```

**I.12.11, seed 202612063, generation 34**

```text
(((((0.78033913037602598 + x2) * x0) + x2) * (0.7460888355837717 + (sin(x4) * (x3 - 1.2631136789417505)))) - ((x2 / (-7.9999999999920641)) - (x1 - 5.7416100477253691)))
```

## Earliest whole law and strongest partial structure

No verified whole-law match appears in any observed trace or committed snapshot. For every run, the trace begins at sequence zero and is contiguous through the last sequence shown above; snapshots are contiguous from generation zero to the listed last generation. These are captured prefixes only. Each target receipt reports `supervisor_cpu_limit`, has no candidate export, and lacks a terminal trace-dropped counter. Accordingly, the post-capture search tail and dropped-record total are unknown; this is missing trace coverage, not an observed mismatch. The leaders and every accurate candidate are observed mismatches under the corrected target comparator.

| Task / seed | Strongest exact target components in saved observations | Evidence location | Interpretation |
|---|---|---|---|
| I.13.12 / 202612061 | `x4*x0*x1` | committed snapshot generation 2 | Prefactor only; neither inverse term nor their difference appeared in this observed expression. Its training MSE was 15,074,582.96. |
| I.13.12 / 202612062 | none of the predeclared composite components | trace sequence 0 | Individual variables do occur, but no exact prefactor or inverse component matched. |
| I.13.12 / 202612063 | none of the predeclared composite components | trace sequence 0 | Variables occur separately; neither the exact prefactor nor inverse component matched. |
| I.12.11 / 202612061 | outer `x0*(...)`, `x1`, `sin(x4)` | committed snapshot generation 23 | These occurred in one expression, but the `x2*x3*sin(x4)` product and `x1+x2*x3*sin(x4)` body did not. Training MSE 123.9770. |
| I.12.11 / 202612062 | `x0`, `x1`, `sin(x4)` separately | committed snapshot generation 0 | The target sine argument and multiplicative body did not match. Training MSE 1,061.9061. |
| I.12.11 / 202612063 | `x0`, `x1`, `sin(x4)` separately | committed snapshot generation 1 | The required product/body did not match. Training MSE 1,051.8002. |

The structural scan identifies observed partials, not an explanation for all unobserved search states. Fitting and selection can only be described through each committed snapshot leader: the leader is what had been retained as best by that generation. Because there is no completed candidate export or final runner result, whether any later fitting, population retention, or final selection changed after the last snapshot is unknown. A whole-law candidate was not observed, so no accurate-candidate selection loss can be established.

For reproducibility, the partial expressions above are the exact captured forms selected by the structural scan:

* I.13.12 / 202612061, snapshot gen 2: `((x4 * (x1 * x0)) / sin(((-6.3814490916092552) - (-6.3728754298769159))))`
* I.13.12 / 202612062, trace seq 0 before fit: `((((x4 * x4) * x2) - (((-3.2832997410619074) / (-2.5530165659529072)) - 4.148573851496101)) * (1.3943125572100232 / (((x0 / (-7.5117840880352507)) - (sin((-1.5705311124969512)) - x2)) - sin((-3.0653551528668146)))))`
* I.13.12 / 202612063, trace seq 0 before fit: `(sin((-1.4672370448595711)) + (-2.7383401230113469))`
* I.12.11 / 202612061, snapshot gen 23: `(((((-0.84101111412912843) * x4) + (((x3 + x4) * sin(x4)) + (x1 + x1))) + (sin(x4) + sin((x1 + (-6.6377468848294301))))) * x0)`
* I.12.11 / 202612062, snapshot gen 0: `((x2 * sin(3.8772095014723895)) - (sin(((((-7.7758876465505082) - x0) / x0) + sin(x1))) / (sin(0.79026378203281666) + (sin(3.4458606938714027) - sin(x4)))))`
* I.12.11 / 202612063, snapshot gen 1: `(sin(sin(x0)) / sin((((sin(x1) + sin(x4)) / sin(sin((-2.0834997398703603)))) + sin(((-4.1902674812157175) - (-6.5625309915592673)))))`

## Formal campaign outcome and preserved charges

The formal result remains **six supervisor terminations, zero candidate exports, and no campaign verifier, scorer, or aggregator result**. The captures are useful diagnostics, but they do not upgrade any failed slot to a successful search. The receipts remain in `out/missed-law-search-diagnosis-20261206/continuation-r02/runs/`; all are `supervisor_cpu_limit` and each was charged 120 CPU-seconds and 120 wall-seconds. Together with the original failed preflight, the preserved total charge is 723.270748 CPU-seconds and 723.4578214000212 wall-seconds. Per-slot target CPU counters are unavailable; do not infer them from the snapshots.

## Disposable supervisor diagnosis

The synthetic before/after comparison used identical 512-row, five-input data, seed, command shape, CPU-0 affinity, adapter, trace and fsynced snapshot behavior, and 110-second adapter graceful-stop setting. Each arm wrote to its own fresh capture directory. The only changed limit was the supervisor CPU reservation.

An initial disposable 3-second-cap rehearsal also produced trace/snapshot files but its local result serializer rejected byte streams. It is preserved in a separate directory and excluded from the paired measurement table; the paired runs below used a corrected serializer and distinct fresh capture directories.

| Synthetic arm | Supervisor CPU allowance | Outcome | Wall seconds | Supervisor CPU | Target CPU | Trace records | Snapshots | Candidate output |
|---|---:|---|---:|---:|---:|---:|---:|---|
| Before | 3 s | `supervisor_cpu_limit` | 106.648 | unknown (no result record) | unknown | 5,261 | 41 | absent |
| After | 8 s | `completed` at 110 s graceful stop | 110.429 | 3.610160 s | 73.875865 s | 5,439 | 42 | present |

The successful run separates the 3.610-second supervisor `RUSAGE_SELF` measurement from target-stage CPU; target CPU was 73.876 seconds, so target work did not consume the supervisor's 3-second process allowance. The before run's failed supervisor did not publish its self/target split; its `wait4` process-tree CPU was 3.510762 seconds and cannot be attributed between the worker and children. Source inspection identifies the supervisor's recurring `/proc` process-tree discovery and process-group RSS/CPU sampling (250 ms cadence), pipe handling, and child cleanup as its own work. The exact per-function CPU split is unavailable, so no finer attribution is claimed. The successful arm's supervisor CPU exceeded the default 3-second cap and fit within an 8-second allowance.

Disposable over-budget controls remained effective with the 8-second supervisor allowance. A synthetic CPU burner with a 1-second target CPU cap ended as `cpu_limit` at 1.830 seconds elapsed (measured target CPU 1.015 seconds). A synthetic CPU burner with a 1-second target wall cap ended as `timed_out` at 1.188 seconds elapsed. These controls demonstrate the supervisor reservation does not relax target CPU or wall enforcement.

For future frozen runs of this same trace-heavy workload, reserve 8 supervisor CPU-seconds per slot (within the existing policy ceiling) instead of 3. This is a research configuration recommendation only; production defaults and the already consumed live continuation are unchanged. It does not authorize or request target retries.

## Evidence and reproduction

`source/reanalyze_captures.py` reproduces the corrected law checks and snapshot diagnostics from the saved trace/snapshot files and the frozen CSVs. `source/measure_supervisor.py` runs only disposable synthetic work using the exact bounded-process implementation. `outputs/corrected-analysis.json` and `outputs/supervisor/measurements.json` contain machine-readable results. `EVIDENCE.SHA256` binds all seven receipts, all six trace/snapshot/commit/latest files, both analysis scripts, the imported scoring source, frozen input rows, measurements, and this report. Revision 02 and its outputs remain preserved as the original qualification record.
