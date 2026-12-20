# Genetik post-PR #133 competitive benchmark

## Executive result

The frozen 255-search comparison completed and the production execution gate verified the full ledger. The primary numerical-recovery totals were **Genetik A 3/51, B 3/51, C 3/51, PySR 27/51, and PyOperon 9/51**. All three Genetik recoveries were on Feynman I.12.1; the exported expression was the exact simple product `x0 * x1`. The independent comparison found no recovery difference between A, B and C in these runs. PySR recovered more often than each Genetik configuration (24 wins, 0 losses, 27 ties in paired outcomes); PyOperon had 8 wins, 2 losses and 41 ties against each Genetik configuration.

This is a **configured-policy comparison**, not a matched-compute experiment. Full process-tree CPU across the 51 runs was 138 s (A), 127 s (B), 136 s (C), 5,875 s (PySR) and 2,451 s (PyOperon). PySR and PyOperon thus received and consumed substantially more per-search computation. The results establish a large recovery gap under the frozen policies, but do not isolate search quality from compute allocation.

## Frozen protocol and integrity

- Protocol SHA-256: `b7d75c01be5152ecd51bd8494c81fce09cbe5933384ca2a44f8b0b890103a15c`
- Genetik source revision: `cd0818bc04604df6aa29d09409dfd3d02efd9178`
- Execution gate revision: `6886d6034a0b4c38b2160fe320a023fb23861572`
- Matrix: 15 workloads × 5 configurations with 51 scheduled searches per configuration (three seeds for most workloads, five for difficult/recent and Feynman workloads).
- The active ledger retained its nine historical reservations and charges. The approved ceiling was 282 lifetime invocations; all 282 were reserved and completed. Final gate verification returned `valid`.
- Cumulative ledger charges: **9,914.326 CPU s and 11,532.980 elapsed s**, within the authorized 18,000 CPU s and 25,200 elapsed s. The search-only receipt reconstruction below excludes non-search stages and historical charges.
- Production preflight: all 255 deterministic synthetic bindings passed exact independent scoring. Adapter qualification: 10 actual searches (all five configurations on historical and recent fixture schemas) passed the production qualification verifier.

The frozen scorer output and aggregate report were not edited. That aggregate has null process-tree CPU columns because its stage descriptor does not forward execution receipts. For this report, process-tree CPU and elapsed times were joined **offline** from ledger events and authenticated execution receipts. Each of the 255 search receipts matched its ledger hash, run ID and protocol; all timing values were present. The sanitized result files contain receipt hashes but no receipt paths, host paths or assessment prediction vectors.

## Recovery and failure counts

Recovery follows the frozen task-family thresholds: historical and Feynman tasks use normalized RMSE ≤ 1e-4; recent tasks use held-out MSE ≤ 1e-4. This is numerical recovery, not proof of mathematical equivalence. There were 218 independently scored exports and 37 unavailable/invalid exports.

| Configuration | Recovered | Scored exports | Invalid/unavailable | Process CPU (s) | Process elapsed (s) | Recoveries / CPU s | Median held-out MSE (scored) | Median normalized RMSE (scored) | Median nodes / depth | Median / max RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A — Genetik conventional | 3/51 | 46 | 5 | 137.753 | 167.596 | 0.0218 | 1.460e-2 | 0.1208 | 13 / 6 | 58.5 / 67.3 |
| B — Genetik + final refinement | 3/51 | 48 | 3 | 127.034 | 153.267 | 0.0236 | 1.547e-2 | 0.1202 | 13 / 6 | 58.3 / 67.5 |
| C — Genetik + refinement + constructive initialization | 3/51 | 48 | 3 | 135.685 | 163.700 | 0.0221 | 1.132e-2 | 0.1003 | 16 / 7 | 58.4 / 66.7 |
| PySR | 27/51 | 33 | 18 | 5,875.244 | 6,960.882 | 0.00460 | 7.470e-25 | 8.643e-13 | 25 / 8 | 881.0 / 906.9 |
| PyOperon | 9/51 | 43 | 8 | 2,451.060 | 2,858.101 | 0.00367 | 2.315e-3 | 0.0481 | 20 / 6 | 139.7 / 140.3 |

Invalid/unavailable means the scheduled run did not yield an export that could be verified and independently scored. It is not counted as mathematical recovery. By framework, Genetik A had 5 `invalid_export`, B 3 and C 3; PySR had 18 `invalid_export`; PyOperon had 8 `inconsistent_export`. Candidate runner outputs existed for all scheduled IDs, but these exports did not satisfy the verified/scored path. Process peak RSS is the maximum reported by each bounded process tree. Candidate counters are implementation-specific and not directly comparable: Genetik reported 57,041 / 51,956 / 53,529 candidate evaluations for A/B/C, PyOperon reported 5,148,701 native evaluations, and PySR exposes only Hall-of-Fame row count (not a native evaluation count). These are not treated as equivalent units or used for cross-framework throughput claims.

### Workload-by-workload recovery

Cells show numerical recoveries / scheduled searches. See `results/scorecard.csv` for scored/unavailable counts and median errors by workload and configuration.

| Workload | A | B | C | PySR | PyOperon |
|---|---:|---:|---:|---:|---:|
| polynomial | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| pole_free_rational | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| sinusoidal | 0/3 | 0/3 | 0/3 | 3/3 | 1/3 |
| rational_plus_sinusoidal | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| multivariate_interaction | 0/3 | 0/3 | 0/3 | 3/3 | 0/3 |
| mixed_interaction | 0/5 | 0/5 | 0/5 | 5/5 | 2/5 |
| nested_composition | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 |
| logarithmic_radical | 0/3 | 0/3 | 0/3 | 2/3 | 1/3 |
| nonlinear_product | 0/3 | 0/3 | 0/3 | 1/3 | 2/3 |
| exponential_cosine | 0/3 | 0/3 | 0/3 | 2/3 | 2/3 |
| new_softplus_radical | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| new_rational_trig_interaction | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| Feynman I.12.1 | 3/3 | 3/3 | 3/3 | 3/3 | 1/3 |
| Feynman I.13.12 | 0/5 | 0/5 | 0/5 | 3/5 | 0/5 |
| Feynman I.12.11 | 0/5 | 0/5 | 0/5 | 5/5 | 0/5 |

The family totals are: historical A/B/C 0/15 each, PySR 6/15, PyOperon 1/15; recent A/B/C 0/23 each, PySR 10/23, PyOperon 7/23; Feynman A/B/C 3/13 each, PySR 11/13, PyOperon 1/13.

## Paired comparisons and uncertainty

All recovery pairings are by workload and protocol seed. Exact two-sided sign tests condition on discordant pairs (ties excluded):

| Baseline → candidate | Wins | Losses | Ties | Exact two-sided sign p |
|---|---:|---:|---:|---:|
| A → B | 0 | 0 | 51 | 1.000 |
| B → C | 0 | 0 | 51 | 1.000 |
| A → C | 0 | 0 | 51 | 1.000 |
| A → PySR | 24 | 0 | 27 | 1.19e-7 |
| B → PySR | 24 | 0 | 27 | 1.19e-7 |
| C → PySR | 24 | 0 | 27 | 1.19e-7 |
| A → PyOperon | 8 | 2 | 41 | 0.109 |
| B → PyOperon | 8 | 2 | 41 | 0.109 |
| C → PyOperon | 8 | 2 | 41 | 0.109 |

These are descriptive paired tests over the frozen matrix, not a population-wide guarantee. Workloads have small seed counts, and the planned comparison was not a compute-matched randomized trial. No multiplicity-adjusted confirmatory inference is claimed.

## Genetik configuration contributions

- **B versus A:** no numerical recovery changes (0/0/51 paired wins/losses/ties). B had three fewer invalid exports and 10.7 fewer measured process CPU seconds overall, but these totals do not establish that refinement caused the difference. Its median held-out MSE was slightly higher than A's.
- **C versus B:** no recovery changes. C's median held-out MSE was lower overall, but its median expression was larger (16 vs. 13 nodes) and no recovery threshold changed. This is descriptive only.
- **C versus A:** no recovery changes. C had two fewer invalid exports and a lower median held-out MSE on scored exports, at slightly higher CPU cost and complexity.
- A/B/C all recovered Feynman I.12.1, with exact expression `x0 * x1`; none recovered the other two Feynman laws under threshold. Across the remaining 48 runs in each configuration there were no threshold recoveries.

C's initializer succeeded in **15/51** searches, with two constructed expressions each (30 total), all five historical workloads × three seeds. It returned resource-limit fallback in **36/51**: every recent and Feynman search. Thus this result does not test successful constructive initialization on most of the composition-heavy or Feynman cases. All scheduled C searches remain in the primary denominator.

## Equations and complexity

A few representative threshold successes (the complete per-run set is in `results/per-run-results.csv`):

- Genetik A/B/C, Feynman I.12.1: `x0 * x1`, held-out MSE `3.736e-30`, 3 nodes, depth 2. This directly matches the reference product and is an exact mathematical recovery.
- PySR, mixed interaction seed 202612190101: `((x0 * 0.4) + sin(x1 * x0)) - ((x1 + x1) * 0.1)`, held-out MSE 0.
- PyOperon, mixed interaction seed 202612190102: `sin(((-5.385... * x1) * (-0.185... * x0))) - ((-0.4 * x0) - (-0.2 * x1))`, held-out MSE `3.98e-17`. It is numerically accurate; no exact equivalence claim is made for this exported expression.
- PySR, Feynman I.12.11 includes an expression that numerically recovers the target on assessment observations; expressions contain cancellations and small coefficients, so numerical agreement alone is not treated as proof.

![Recovery versus CPU](results/recovery-vs-cpu.png)

![Held-out accuracy versus expression size](results/accuracy-vs-complexity.png)

## Cost and framework configuration

The outer protocol allowed 30 CPU / 40 wall seconds for each Genetik run, 135 / 205 for PySR, and 65 / 90 for PyOperon. Adapter inner process deadlines were 36, 198 and 83 seconds respectively; search timeout was 52 seconds for all adapters. The measured table above uses authenticated process-tree totals, which include startup and teardown. Summed process-tree elapsed is wall-clock accumulation across serial runs, not campaign wall duration.

Adapter-observed median timings where reported:

| Framework | Adapter CPU / elapsed median (s) | Startup median (s) | Search + fit median (s) |
|---|---:|---:|---:|
| Genetik A | 1.38 / 1.69 | not separately emitted | not separately emitted |
| Genetik B | 1.25 / 1.52 | not separately emitted | not separately emitted |
| Genetik C | 1.81 / 2.09 | not separately emitted | not separately emitted |
| PySR | 107.49 / 136.08 | 9.54 | 124.92 |
| PyOperon | 46.43 / 55.29 | 2.00 | 52.04 |

PySR used PySR/SymbolicRegression.jl 2.7.2 and Julia 1.10.3: one population of 64, serial deterministic search, `+ - * /`, with `sin` on historical/Feynman and `sin cos exp log sqrt` on recent workloads; max size 25/depth 8; BFGS constant optimization (two restarts; 10,000 function-call limit; optimize probability 0.14). Candidate selection used training Hall-of-Fame loss, complexity, then expression text. Julia startup/compilation is included in process-tree timing. 18 exports did not pass verification, and their measured costs remain in CPU totals.

PyOperon was version 0.6.2 (core commit recorded in adapter output), single thread, population/pool 128, `+ - * /` and grammar-family unary symbols, max length 25/depth 8, LM optimizer 10 iterations, local/Lamarckian search probability 1.0; model selection used training MSE. The adapter independently re-evaluated exported expressions against native predictions. Eight exports were inconsistent and their measured costs remain included.

Genetik used the pinned production executable from the reviewed post-PR #133 source, compiled with `g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread`, and A/B/C frozen search/fitting settings, with A no final refinement, B final refinement, and C the same refinement plus six-node/two-slot constructive provider. C's construction/fallback metrics above are from actual run outputs. Genetik operator vocabulary was bound in each workload's frozen run manifest; A/B/C grammar and settings were identical except the two requested features.

Training and assessment input bundles were distinct and bound in protocol manifests. Each framework selected candidates with training information only; the independent scorer evaluated exports on sealed assessment rows. Assessment values and predictions are not included in this repository evidence. The common independent evaluator verified grammar, domains, prediction count and independent errors. The frozen protocol binds one shared configuration per strategy; no post-outcome configuration changes are recorded.

## Interpretation and limitations

1. PySR led numerical recovery under this policy, especially on mixed interaction, multivariate interaction, sinusoidal, and Feynman I.13.12/I.12.11. Its CPU cost was roughly 42.6× Genetik A's and 2.4× PyOperon's in aggregate. Thus the outcome is evidence about the configured policies, not evidence that PySR is intrinsically more efficient at equal compute.
2. PyOperon outperformed Genetik on recovery count (9 vs. 3) but lost 8 exports to consistency checks. Its recovery advantage over Genetik was not statistically supported by the exact paired sign test (p=0.109) in this small matrix.
3. PR #132 refinement did not change recovery count here. PR #133 construction had successful construction only on historical workloads and did not add recoveries over B. It slightly reduced median test error across scored runs, while increasing expression size; that pooled difference is descriptive and includes differing export availability.
4. Genetik's principal measured weakness was structural recovery on mixed interaction and the two difficult Feynman laws. The runs do not establish whether the cause was structure generation, fitting, or lower search work. The constructor fallback rate is a concrete coverage limitation; the remaining mechanism attribution requires traces that this frozen production campaign did not collect.
5. The 37 invalid/inconsistent exports materially reduce competitor score coverage; all remain failures in recovery counts. The 15 workloads, 51 seeds per configuration, small within-workload seed counts, and single configured budget limit generalization and uncertainty claims. There was no genuinely matched-CPU execution and no recovery-versus-CPU curve.

## Engineering opportunities, ranked

1. **Make equation recovery more compute-efficient on interaction/composition and Feynman structures.** Evidence: Genetik recovered 0/10 mixed-interaction and 0/10 I.13.12/I.12.11 runs, while PySR recovered 5/5, 3/5, and 5/5 respectively with a much larger measured CPU allowance. Cost is likely substantial; correctness risk is medium if search policy changes. This is the highest impact, but mechanism remains to be isolated.
2. **Reduce constructive-initializer fallback on larger/dimensional workloads.** Evidence: C fell back in 36/51 runs, all recent and Feynman runs; the 64 MiB limit is frozen. A targeted memory/work profile followed by a matched-compute qualification would distinguish safe efficiency from changing construction behavior. Correctness risk is low for buffer reuse, higher for altered screening.
3. **Improve export consistency and candidate availability in competitor adapters/reporting.** Evidence: 26/102 competitor exports were invalid/inconsistent. This improves valid comparisons and repeatability rather than Genetik search quality, and should not be mistaken for an algorithmic recovery gain. Risk is moderate because equation semantics/export parity must remain strict.

### Recommended next experiment

Run a narrowly scoped **matched-process-CPU Genetik search-budget scaling** experiment on mixed interaction, nested composition, and the three Feynman tasks. Compare A/B/C against the existing PySR/PyOperon runs only as reference points, not as fresh confirmatory samples. Give Genetik 1×, 4× and 16× its measured median process CPU allowance, retain identical data/grammar/fitness criteria, and collect candidate traces plus fitting-success diagnostics. Predeclare success as at least a 20 percentage-point recovery increase over A at the matched PyOperon CPU point on the difficult workload set, no loss on I.12.1, and positive held-out accuracy improvement without >25% median node-count growth. A/C should remain separate to test initializer contributions. If recovery does not improve with CPU, prioritize structural search; if it does, budget utilization is the nearer issue. This avoids repeating unsuccessful mutation, archive, restart and small allocation experiments and directly addresses the central unmatched-compute limitation.

## Reproduction and files

The sanitized files are in `analysis/results/`. To rebuild them from the durable active package (with the approved runtime environment variables set), run:

```sh
python3 research/competitive_benchmark_post_pr133_20261219/analysis/build_evidence.py \
  --repo . \
  --program-dir "$GENETIK_RESEARCH_DATA_ROOT/research-runs/competitive-benchmark-post-pr133-20261219/durable-successor-r2" \
  --output-dir research/competitive_benchmark_post_pr133_20261219/analysis/results
python3 research/competitive_benchmark_post_pr133_20261219/analysis/make_plots.py \
  --results research/competitive_benchmark_post_pr133_20261219/analysis/results
```

`build_evidence.py` first invokes production `verify-program`, then rechecks protocol and stage receipt hashes, ledger-bound search receipts, candidate identities and timing completeness before writing the sanitized CSV/JSON. Assessment prediction vectors, sealed rows, raw adapter output, and private machine-specific paths are not part of this PR.
