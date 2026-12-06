# Prospective PMLB equation-discovery comparison

This is a three-task screen comparing ordinary Genetik, PySR, and PyOperon. The inputs, settings, seeds, and order were frozen before any target search in pre-target freeze commit `de0c01f8ad9334627dd92373936193cc70448576`. Target searches ended before selection commit `76f21ae8ad5a40eadaaa36f99d10aecb618dfa59`; the nine model selections were frozen there before held-out scoring.

## Result summary

| Task | Genetik recovery | PySR recovery | PyOperon recovery |
|---|---:|---:|---:|
| feynman_I_12_1 | 1/1 | 1/1 | 0/1 |
| feynman_I_13_12 | 0/1 | 1/1 | 0/1 |
| feynman_I_12_11 | 0/1 | 1/1 | 0/1 |

At the task/framework level, Genetik recovered **1/3**, PySR **3/3**, and PyOperon **0/3**. The saved-equation assessment records PySR recovery in all three tasks. All nine PySR slots timed out, and retained contemporaneous evidence identifies none of their equations as present by the 120-second deadline; availability is unknown for every slot. The two counts are reported separately below. PySR's selected I.12.11 equation is symbolically equivalent after exact cancellation; its I.13.12 equation passes the numerical threshold but is not exactly equivalent because the saved expression retains a tiny nonzero term. Genetik exactly recovered the three-node I.12.1 product.

## Frozen inputs and protocol

- PMLB repository snapshot: [`7c1f4bdc00136dc2e55c87fa6b8ba6e8af6d1a68`](https://github.com/EpistasisLab/pmlb/tree/7c1f4bdc00136dc2e55c87fa6b8ba6e8af6d1a68); each dataset payload is pinned by its SHA-256/LFS OID below. The source files are the upstream tab-separated, gzipped payloads.
- Anonymous input columns are source-order `x0..xN-1`; search and fitting receive only the 512-row training CSV. A SHA-256 rank over source row indices fixes 512 training and 2,048 disjoint held-out rows per task, shared by every framework and seed. The held-out files were not read until the selected-winner freeze existed.
- Three paired seeds: `202612061`, `202612062`, `202612063`; task order and rotating within-seed framework order are in [protocol.json](protocol.json). The common grammar is `{+, −, ×, ÷, sin}`. One configuration per framework, one CPU, and a 120-second startup-inclusive outer timeout were frozen. Full package, runtime, and configuration details are in [protocol.json](protocol.json) and [environment-lock.json](environment-lock.json).
- Search sees no reference law or semantic variable name. After selection freeze, scoring maps source headers to anonymous columns. PMLB profile pages identify the column order and observed variable ranges: [I.12.1](https://epistasislab.github.io/pmlb/profile/feynman_I_12_1.html), [I.13.12](https://epistasislab.github.io/pmlb/profile/feynman_I_13_12.html), and [I.12.11](https://epistasislab.github.io/pmlb/profile/feynman_I_12_11.html). Reference laws follow the Feynman equation table in [the ICLR 2023 AI-Feynman comparison](https://openreview.net/pdf?id=OPGy07PojsZ) and [the ICLR 2024 supplementary equation table](https://openreview.net/attachment?id=1iKydVG6pL&name=supplementary_material).

| Dataset | Input columns in source order | PMLB payload SHA-256 / LFS OID | Training CSV SHA-256 | Held-out CSV SHA-256 |
|---|---|---|---|---|
| feynman_I_12_1 | mu, Nn | `9e1ec477e8af8356c3b731f8815f19b57bb404bd7c1629a2020bc9d90b0c028a` | `d73de3027b0ca8d464cfa9004d4fe1960199251de0524accfc285a7214b147a1` | `78e9a40b42541457f6051218730326e5a2557238f98a842edda710d4380d4001` |
| feynman_I_13_12 | m1, m2, r1, r2, G | `76f7da5887312e52fdf5c412b82f47eeadba34a9bea06b9c72379eed76ef5029` | `331ae70e57d60c7cceab85aa513cb5bdb3c0d977354ccf08e4394a1d122ed321` | `5fee8d10a77558cb07c1ba567369c7aa62e1af80ad755def8271ec0cb9b421f6` |
| feynman_I_12_11 | q, Ef, B, v, theta | `4f3e3e20b8bbb92e7f35d7eb0bb80dcfdf28bafc48a7fb51f0fd868d8ba64ed6` | `761f4651782df6be33a305d406eaa4c18b8a9d2d3fa61a8704388451d44819eb` | `46bf3cd4cca579214b99e937f0e7bbe8477d0475f32d932ab348f36b20328227` |

The post-freeze reference mappings were `x0*x1`; `x4*x0*x1*(1/x3 - 1/x2)`; and `x0*(x1 + x2*x3*sin(x4))`, respectively. Every feature in the pinned source files lies within `[1,5]`; the source-domain check conservatively evaluates each candidate over `[1,5]^N`. `valid` means interval arithmetic excludes zero from every divisor; `uncertain` means a divisor interval crosses zero, so domain safety was not established.

## Qualification and measured costs

The final adapter qualification used five anonymous inputs and 96 synthetic rows. All three adapters produced exports that were parsed and independently scored. Three 0.25-second deadline probes recorded explicit timeout status. The final v4 success runs cost **150.70 s wall / 98.39 s CPU**; deadline probes cost **0.83 s wall / 0.71 s CPU**. Earlier qualification attempts, including one cold PySR timeout and a PyOperon interpreter mismatch, are preserved; all 15 recorded qualification attempts together cost **365.91 s wall / 246.23 s CPU**. These are separate from target-search cost.

The held-out scoring and symbolic/domain assessment pass cost **26.86 s wall / 20.09 s CPU**. The scorer verified the selection-freeze checksums before opening held-out CSVs and evaluated all 27 exported equations plus the nine selected winners.

## Execution deviation

The supervisor's watchdog checked every 50 ms, sent a timeout signal at the 120-second deadline, then allowed up to five seconds before killing a worker. `wall_seconds` includes polling and cleanup. Thus all nine PySR slots are marked `timeout`, and their measured wall durations were 120.22–125.15 seconds (maximum 5.15 seconds beyond the configured deadline). This is a per-slot elapsed-time deviation from the requested 120-second outer limit. No slot was retried. The 27 measured target-slot wall durations sum to **3095.51 s (51.59 min)**, below the 54-minute aggregate allowance; measured process CPU sums to **2623.51 s**. The wall overrun is watchdog polling/termination time after the deadline signal, but remains included in elapsed wall measurements.

| Framework | Slots | Status | Total wall seconds | Total CPU seconds | Added-work counter |
|---|---:|---|---:|---:|---|
| Genetik | 9 | 9 completed; 0 timed out | 990.76 | 854.62 | candidate evaluations and fitting loss attempts |
| PySR | 9 | 0 completed; 9 timed out | 1087.20 | 907.61 | not exposed by adapter |
| PyOperon | 9 | 9 completed; 0 timed out | 1017.56 | 861.28 | candidate fitness evaluations |

## Three outcomes

**Numerical recovery** is held-out RMSE divided by `max(1, RMS(training targets))` at or below `1e-6`. **Continuous error** is reported as held-out RMSE and normalized RMSE whether or not that threshold passes. **Symbolic equivalence** is assessed separately by exact simplification; when no exact proof was found, a high-precision rational-point witness can disprove equivalence. `undecidable` is used if neither route settled it. Reference equations were introduced only after the selection freeze.

### Paired held-out normalized error changes

Changes are PySR or PyOperon normalized RMSE minus Genetik normalized RMSE for the same task and seed; negative favors the named framework.

| Task | Seed | Genetik nRMSE | PySR nRMSE | Δ PySR−Genetik | PyOperon nRMSE | Δ PyOperon−Genetik |
|---|---:|---:|---:|---:|---:|---:|
| feynman_I_12_1 | 202612061 | 1.890706e-16 | 2.011721e-16 | 1.210154e-17 | 2.802249 | 2.802249 |
| feynman_I_12_1 | 202612062 | 1.890706e-16 | 2.049192e-16 | 1.584862e-17 | 0.9973642 | 0.9973642 |
| feynman_I_12_1 | 202612063 | 1.890706e-16 | 1.994406e-16 | 1.037002e-17 | 0.9973642 | 0.9973642 |
| feynman_I_13_12 | 202612061 | 0.341269 | 3.394987e-16 | -0.341269 | 1.946812e-05 | -0.3412495 |
| feynman_I_13_12 | 202612062 | 0.4926897 | 3.23127e-16 | -0.4926897 | 0.1927658 | -0.2999239 |
| feynman_I_13_12 | 202612063 | 0.3075851 | 3.205097e-16 | -0.3075851 | 1.212266e-05 | -0.307573 |
| feynman_I_12_11 | 202612061 | 0.2349363 | 3.218633e-16 | -0.2349363 | 0.0002352598 | -0.234701 |
| feynman_I_12_11 | 202612062 | 0.250144 | 3.376242e-16 | -0.250144 | 1.19763e-05 | -0.2501321 |
| feynman_I_12_11 | 202612063 | 0.1305573 | 3.254328e-16 | -0.1305573 | 0.0002471823 | -0.1303101 |

### Per-seed recovery and PySR deadline availability

“Saved equation” recovery uses the exported expression scored in the frozen assessment. “Deadline-confirmed” counts only a contemporaneous record proving the selected equation existed by launch +120 s; unknown slots are not counted as confirmed failures or successes. The PySR run records identify `capture_source` as `persisted hall-of-fame fallback`; their supervisor records show `wall_timeout`. No in-process equation-capture event, timestamped Hall-of-Fame update, or deadline snapshot was retained. The CSV Hall of Fame was read after supervisor exit and therefore proves saved-equation presence only.

| Task | Seed | Genetik saved recovery | PySR saved recovery | PySR deadline-confirmed recovery | PySR availability | PyOperon saved recovery |
|---|---:|---|---|---|---|---|
| feynman_I_12_1 | 202612061 | yes | yes | no | deadline availability unknown | no |
| feynman_I_12_1 | 202612062 | yes | yes | no | deadline availability unknown | no |
| feynman_I_12_1 | 202612063 | yes | yes | no | deadline availability unknown | no |
| feynman_I_13_12 | 202612061 | no | yes | no | deadline availability unknown | no |
| feynman_I_13_12 | 202612062 | no | yes | no | deadline availability unknown | no |
| feynman_I_13_12 | 202612063 | no | yes | no | deadline availability unknown | no |
| feynman_I_12_11 | 202612061 | no | yes | no | deadline availability unknown | no |
| feynman_I_12_11 | 202612062 | no | yes | no | deadline availability unknown | no |
| feynman_I_12_11 | 202612063 | no | yes | no | deadline availability unknown | no |

The full per-slot deadline source citations are recorded in [the PySR deadline audit](outputs/pysr-deadline-audit.csv). Each row cites that slot’s `run-record.json` and `supervisor.json`; these establish post-exit fallback capture and timeout, not the timestamp when the equation first entered the Hall of Fame.

### Retrospective exact candidates in saved PySR halls of fame

This is a post hoc scan of the nine saved Hall-of-Fame CSVs, not the benchmark’s training-selected result. Exact symbolic simplification verified the candidate against the published law. Divisors were checked over the declared source box `[1,5]^N`: the inverse-distance candidates divide only by positive input variables; the product and sine-law candidates have no divisors. For each task, the frozen PySR winner remained the training-selected seed 202612063 (equation shown in that task’s scorecard); the “frozen winner” column gives its common-node count.

| Task | Seed | Smallest exact HOF complexity | Exact HOF candidate | Frozen winner (seed; nodes) |
|---|---:|---:|---|---|
| feynman_I_12_1 | 202612061 | 3 | `x1 * x0` | 202612063; 25 |
| feynman_I_12_1 | 202612062 | 3 | `x1 * x0` | 202612063; 25 |
| feynman_I_12_1 | 202612063 | 3 | `x0 * x1` | 202612063; 25 |
| feynman_I_13_12 | 202612061 | 13 | `(x2 - x3) * (x1 * ((x4 / (x3 / x0)) / x2))` | 202612063; 23 |
| feynman_I_13_12 | 202612062 | 13 | `((x1 / (x3 / x0)) / (x2 / x4)) * (x2 - x3)` | 202612063; 23 |
| feynman_I_13_12 | 202612063 | 13 | `(((x2 - x3) * (x1 * x0)) / x2) * (x4 / x3)` | 202612063; 23 |
| feynman_I_12_11 | 202612061 | 10 | `(((x3 * x2) * sin(x4)) + x1) * x0` | 202612063; 22 |
| feynman_I_12_11 | 202612062 | 10 | `(x1 + ((x3 * x2) * sin(x4))) * x0` | 202612063; 22 |
| feynman_I_12_11 | 202612063 | 10 | `x0 * (x1 + ((x3 * x2) * sin(x4)))` | 202612063; 22 |

The machine-readable per-seed result, with its source Hall-of-Fame path and domain-validity decision, is in [pysr-hof-retrospective.csv](outputs/pysr-hof-retrospective.csv). These exact alternatives do not replace or alter the frozen winners.

### What Genetik artifacts establish on the two missed tasks

For I.13.12 and I.12.11, each saved Genetik `adapter.json`/`run-record.json` records candidate-evaluation count and the final returned equation; the final returned candidate was not numerically recovered. The artifacts do not contain candidate lineage or population snapshots, so they cannot establish whether an equivalent expression was ever generated or retained. The task-level training selection still chose seed 202612063 in both tasks; its equation is the final selected equation shown in the scorecard below.

| Task | Seed | Candidate evaluations recorded | Target law generated? | Target law retained? | Final returned common nodes | Recovery |
|---|---:|---:|---|---|---:|---|
| feynman_I_13_12 | 202612061 | 8,082 | unknown | unknown | 24 | no |
| feynman_I_13_12 | 202612062 | 6,070 | unknown | unknown | 25 | no |
| feynman_I_13_12 | 202612063 | 6,854 | unknown | unknown | 25 | no |
| feynman_I_12_11 | 202612061 | 8,220 | unknown | unknown | 25 | no |
| feynman_I_12_11 | 202612062 | 7,883 | unknown | unknown | 22 | no |
| feynman_I_12_11 | 202612063 | 7,334 | unknown | unknown | 25 | no |

### All 27 scheduled seed outcomes

Each row retains process status independently from export validity. `syntax+finite` means the saved expression parsed under the frozen grammar and returned finite training predictions. Native-vector parity is shown separately where an adapter exposed predictions. Work units are framework-specific and are not directly comparable.

| Task | Seed | Framework | Status | Export | Nodes | Train MSE | Held-out RMSE | Held-out nRMSE | Recovery | Symbolic | Divisors | Native parity | CPU s | Wall s | Added work |
|---|---:|---|---|---|---:|---:|---:|---:|---|---|---|---|---:|---:|---|
| feynman_I_12_1 | 202612061 | Genetik | completed | yes | 3 | 4.1e-30 | 1.9328e-15 | 1.8907e-16 | yes | proved | valid | not_provided_by_adapter | 88.55 | 110.1 | 9122 candidates / 151999 fit-loss calls |
| feynman_I_12_1 | 202612061 | PySR | timeout | yes | 23 | 4.1823e-30 | 2.0565e-15 | 2.0117e-16 | yes | disproved | valid | not_provided_by_adapter | 91 | 120.272 | not exposed |
| feynman_I_12_1 | 202612061 | PyOperon | completed | yes | 35 | 824.92 | 28.646 | 2.8022 | no | disproved | valid | mismatch (4 rows differ) | 86.37 | 113.371 | 56581 fitness evaluations |
| feynman_I_12_1 | 202612062 | PySR | timeout | yes | 23 | 3.6856e-30 | 2.0948e-15 | 2.0492e-16 | yes | disproved | valid | not_provided_by_adapter | 89.64 | 120.221 | not exposed |
| feynman_I_12_1 | 202612062 | PyOperon | completed | yes | 7 | 104.5 | 10.195 | 0.99736 | no | disproved | valid | match | 85.25 | 113.727 | 923966 fitness evaluations |
| feynman_I_12_1 | 202612062 | Genetik | completed | yes | 3 | 4.1e-30 | 1.9328e-15 | 1.8907e-16 | yes | proved | valid | not_provided_by_adapter | 83.24 | 110.09 | 9397 candidates / 147977 fit-loss calls |
| feynman_I_12_1 | 202612063 | PyOperon | completed | yes | 30 | 104.5 | 10.195 | 0.99736 | no | disproved | valid | match | 89.31 | 113.332 | 188965 fitness evaluations |
| feynman_I_12_1 | 202612063 | Genetik | completed | yes | 3 | 4.1e-30 | 1.9328e-15 | 1.8907e-16 | yes | proved | valid | not_provided_by_adapter | 92.24 | 110.136 | 10618 candidates / 172883 fit-loss calls |
| feynman_I_12_1 | 202612063 | PySR | timeout | yes | 25 | 3.6239e-30 | 2.0388e-15 | 1.9944e-16 | yes | disproved | valid | not_provided_by_adapter | 99.18 | 120.285 | not exposed |
| feynman_I_13_12 | 202612061 | Genetik | completed | yes | 24 | 13.098 | 3.2584 | 0.34127 | no | disproved | uncertain | not_provided_by_adapter | 91.9 | 110.092 | 8082 candidates / 129620 fit-loss calls |
| feynman_I_13_12 | 202612061 | PySR | timeout | yes | 25 | 8.1955e-30 | 3.2415e-15 | 3.395e-16 | yes | disproved | valid | not_provided_by_adapter | 99.84 | 125.15 | not exposed |
| feynman_I_13_12 | 202612061 | PyOperon | completed | yes | 39 | 3.045e-08 | 0.00018588 | 1.9468e-05 | no | disproved | valid | mismatch (95 rows differ) | 95.26 | 113.184 | 110658 fitness evaluations |
| feynman_I_13_12 | 202612062 | PySR | timeout | yes | 21 | 8.0713e-30 | 3.0852e-15 | 3.2313e-16 | yes | disproved | valid | not_provided_by_adapter | 100.41 | 120.288 | not exposed |
| feynman_I_13_12 | 202612062 | PyOperon | completed | yes | 45 | 3.2984 | 1.8405 | 0.19277 | no | disproved | valid | mismatch (258 rows differ) | 94.56 | 113.009 | 76674 fitness evaluations |
| feynman_I_13_12 | 202612062 | Genetik | completed | yes | 25 | 21.531 | 4.7042 | 0.49269 | no | disproved | valid | not_provided_by_adapter | 98.58 | 110.058 | 6070 candidates / 128747 fit-loss calls |
| feynman_I_13_12 | 202612063 | PyOperon | completed | yes | 41 | 9.2297e-09 | 0.00011575 | 1.2123e-05 | no | disproved | uncertain | mismatch (126 rows differ) | 102.43 | 112.701 | 114020 fitness evaluations |
| feynman_I_13_12 | 202612063 | Genetik | completed | yes | 25 | 8.5785 | 2.9368 | 0.30759 | no | disproved | uncertain | not_provided_by_adapter | 100.07 | 110.1 | 6854 candidates / 137171 fit-loss calls |
| feynman_I_13_12 | 202612063 | PySR | timeout | yes | 23 | 7.9478e-30 | 3.0602e-15 | 3.2051e-16 | yes | disproved | valid | not_provided_by_adapter | 108.58 | 120.246 | not exposed |
| feynman_I_12_11 | 202612061 | Genetik | completed | yes | 25 | 48.683 | 6.9431 | 0.23494 | no | disproved | valid | not_provided_by_adapter | 100.23 | 110.057 | 8220 candidates / 138573 fit-loss calls |
| feynman_I_12_11 | 202612061 | PySR | timeout | yes | 24 | 6.9794e-29 | 9.5121e-15 | 3.2186e-16 | yes | disproved | valid | not_provided_by_adapter | 109.01 | 120.238 | not exposed |
| feynman_I_12_11 | 202612061 | PyOperon | completed | yes | 49 | 4.1995e-05 | 0.0069527 | 0.00023526 | no | disproved | valid | mismatch (100 rows differ) | 102.87 | 112.847 | 112795 fitness evaluations |
| feynman_I_12_11 | 202612062 | PySR | timeout | yes | 25 | 7.3807e-29 | 9.9779e-15 | 3.3762e-16 | yes | disproved | valid | not_provided_by_adapter | 108.89 | 120.251 | not exposed |
| feynman_I_12_11 | 202612062 | PyOperon | completed | yes | 49 | 1.3105e-07 | 0.00035394 | 1.1976e-05 | no | disproved | valid | mismatch (127 rows differ) | 102.84 | 112.712 | 102563 fitness evaluations |
| feynman_I_12_11 | 202612062 | Genetik | completed | yes | 22 | 58.694 | 7.3926 | 0.25014 | no | disproved | valid | not_provided_by_adapter | 100.38 | 110.101 | 7883 candidates / 149956 fit-loss calls |
| feynman_I_12_11 | 202612063 | PyOperon | completed | yes | 42 | 4.6082e-05 | 0.0073051 | 0.00024718 | no | disproved | valid | mismatch (92 rows differ) | 102.39 | 112.675 | 124528 fitness evaluations |
| feynman_I_12_11 | 202612063 | Genetik | completed | yes | 25 | 14.471 | 3.8584 | 0.13056 | no | disproved | valid | not_provided_by_adapter | 99.43 | 110.023 | 7334 candidates / 135990 fit-loss calls |
| feynman_I_12_11 | 202612063 | PySR | timeout | yes | 22 | 6.7521e-29 | 9.6176e-15 | 3.2543e-16 | yes | proved | valid | not_provided_by_adapter | 101.06 | 120.244 | not exposed |

Training verification found **27/27 parseable finite exports** and **0 missing exports**. Nine PySR runs timed out but had a saved Hall-of-Fame expression; those candidates were retained and independently scored. No search call failed to launch. PySR exposes no evaluation counter in this adapter. Genetik stopped cooperatively with its `cancelled` reason at 110 seconds. PyOperon returned normally under the frozen 110-second native max-time setting and reported generations and fitness-evaluation counts, but the adapter does not expose a named native stop reason.
PyOperon exported equations for all nine slots; its public prediction vector matched the printed expression under the frozen `2e-7` tolerance for 2/9. The remaining mismatches are preserved in `training-verification.jsonl` and `heldout-scores.jsonl`; exports remain syntax/finite valid, but the parity mismatch is a material adapter/numeric-precision limitation when interpreting those equation strings.

## Selected equations and task scorecards

Selection was one model per task/framework: among the three seed exports, minimum independently recomputed training MSE, then fewer common expression nodes, lexical equation, and lower seed. The selected equation was fixed before held-out reads. The common size is one node per variable or numeric literal (signed literal counts as one) plus one per operator; it need not equal a framework-native complexity value.

### feynman_I_12_1

| Framework | Selected seed | Common nodes | Parse+finite export | Native vector parity | Run | RMSE | nRMSE | Recovery | Symbolic equivalence | Source divisors | CPU s | Wall s | Added work |
|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|---|
| Genetik | 202612061 | 3 | yes | not_provided_by_adapter | completed | 1.932759e-15 | 1.890706e-16 | yes | proved | valid | 88.55 | 110.1 | 9122 candidates; 151999 fit-loss |
| PySR | 202612063 | 25 | yes | not_provided_by_adapter | timeout | 2.038766e-15 | 1.994406e-16 | yes | disproved | valid | 99.18 | 120.285 | not exposed |
| PyOperon | 202612063 | 30 | yes | match | completed | 10.19548 | 0.9973642 | no | disproved | valid | 89.31 | 113.332 | 188965 fitness evaluations |

**Genetik selected equation (seed 202612061):**

```text
(x0 * x1)
```

**PySR selected equation (seed 202612063):**

```text
x1 * (((sin((x1 * 0.69585213960533) * x1) * sin(x1)) * (((x1 * x0) * (-2.2345673794145476e-19 * x1)) * (x1 * x1))) + x0)
```

**PyOperon selected equation (seed 202612063):**

```text
(sin((-0.00000016103876987)) - ((sin((-0.00000016103876987)) * (sin((-0.00000016103876987)) - (((-0.00000001772669656) * x0) * ((-1.69341123104095459) * x1)))) - (sin((-0.00000016103876987)) - (sin((-0.00000016103876987)) - (((-0.00000001772669656) * x0) * ((-1.69341123104095459) * x1))))))
```

### feynman_I_13_12

| Framework | Selected seed | Common nodes | Parse+finite export | Native vector parity | Run | RMSE | nRMSE | Recovery | Symbolic equivalence | Source divisors | CPU s | Wall s | Added work |
|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|---|
| Genetik | 202612063 | 25 | yes | not_provided_by_adapter | completed | 2.936797 | 0.3075851 | no | disproved | uncertain | 100.07 | 110.1 | 6854 candidates; 137171 fit-loss |
| PySR | 202612063 | 23 | yes | not_provided_by_adapter | timeout | 3.0602e-15 | 3.205097e-16 | yes | disproved | valid | 108.58 | 120.246 | not exposed |
| PyOperon | 202612063 | 41 | yes | mismatch (126 rows differ) | completed | 0.0001157462 | 1.212266e-05 | no | disproved | uncertain | 102.43 | 112.701 | 114020 fitness evaluations |

**Genetik selected equation (seed 202612063):**

```text
((x2 - ((x3 - (-0.052177554459029038)) * 1.0494058348980908)) / (x3 / (((x2 * (-3.6076407595941258)) + ((x4 + (-0.08430976800325371)) * x1)) + ((x0 - (-1.1368944189669221)) * 3.1543161191650073))))
```

**PySR selected equation (seed 202612063):**

```text
(((x0 / x2) * ((x2 - x3) + (-2.7163751213840496e-16 / ((x3 * x3) * (x3 * x3))))) * x4) * (x1 / x3)
```

**PyOperon selected equation (seed 202612063):**

```text
(((8.47836303710937500 * x1) + (((5.82032155990600586 * x2) * (sin(((-0.00001369380606775) * x2)) + (5.23378753662109375 * x1))) / ((-3.59295153617858887) * x3))) * (((((-0.00006680417573079) * x0) - (((-0.00016030474216677) * x2) - ((-4.00784826278686523) * x4))) / sin(((-0.00434090662747622) * x2))) * ((-0.00012774733477272) * x0)))
```

### feynman_I_12_11

| Framework | Selected seed | Common nodes | Parse+finite export | Native vector parity | Run | RMSE | nRMSE | Recovery | Symbolic equivalence | Source divisors | CPU s | Wall s | Added work |
|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|---|
| Genetik | 202612063 | 25 | yes | not_provided_by_adapter | completed | 3.858401 | 0.1305573 | no | disproved | valid | 99.43 | 110.023 | 7334 candidates; 135990 fit-loss |
| PySR | 202612063 | 22 | yes | not_provided_by_adapter | timeout | 9.617616e-15 | 3.254328e-16 | yes | proved | valid | 101.06 | 120.244 | not exposed |
| PyOperon | 202612062 | 49 | yes | mismatch (127 rows differ) | completed | 0.0003539392 | 1.19763e-05 | no | disproved | valid | 102.84 | 112.712 | 102563 fitness evaluations |

**Genetik selected equation (seed 202612063):**

```text
(((((0.43940394258854104 + x2) * x0) + x2) * (0.68352752364295488 + (sin(x4) * (2.1761017333886534 - sin(x3))))) - ((((-5.7294562164680993) + x2) * x1) + 7.999999999995163))
```

**PySR selected equation (seed 202612063):**

```text
x0 * (((((sin(x4) * (x3 * x2)) - 3.320752631155569e-16) + (x3 * 1.978145254993761e-16)) + (x1 - (x3 * 1.978145254993761e-16))) + 3.320752631155569e-16)
```

**PyOperon selected equation (seed 202612062):**

```text
((0.00003420318535063 * x0) - (((((((-259.51135253906250000) * x1) / ((-15.62305068969726562) * x3)) / (((-0.00009690783917904) * x4) - (16.61054611206054688 * x2))) + sin(((-1.00000131130218506) * x4))) * (0.00187938846647739 * x0)) * (((42.43221664428710938 * x3) + sin(((-0.07858631014823914) * x3))) * ((0.00002645214044605 * x1) - ((0.00005363339732867 * x1) - (12.56262683868408203 * x2))))))
```

## Interpretation and recommendation

The clearest repeated difference is the combination of inverse-distance rational structure in I.13.12 and multiplicative trigonometric structure in I.12.11. Across all three paired seeds, PySR exports score at near machine precision on both, while Genetik does not recover either within the `1e-6` threshold. PyOperon approaches both laws more closely than Genetik in some seeds, but none of its selected task winners passes the recovery threshold. On the simpler I.12.1 product, Genetik returns the exact three-node law in every seed; PySR also predicts it to machine precision with a longer expression, and PyOperon does not recover it.

**Recommendation: run a larger, newly frozen benchmark before drawing a general framework conclusion.** This screen gives a repeated PySR advantage on two structures and all three tasks numerically, but every PySR target slot hit the time limit, its equations are larger, and the wall supervisor exceeded the nominal timeout during cleanup. PyOperon’s public-vector parity mismatch also deserves adapter precision review. The evidence supports a follow-up benchmark with a strict kill-at-deadline supervisor and explicit prediction-parity qualification; it does not support changing Genetik production defaults.

All production defaults are unchanged. The source study, raw PMLB payloads, split files, frozen plan, qualification attempts, all 27 run artifacts, verification records, selections, and held-out scores are preserved under this directory. The report checksum and complete artifact checksums are recorded by `checksums.sha256` after verification.
