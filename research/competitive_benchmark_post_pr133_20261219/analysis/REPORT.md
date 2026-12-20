# Genetik post-PR #133 competitive benchmark

## Executive result

The frozen 255-search comparison completed and the production execution gate verified the full ledger. The primary numerical-recovery totals were **Genetik A 3/51, B 3/51, C 3/51, PySR 27/51, and PyOperon 9/51**. Each Genetik configuration recovered Feynman I.12.1 on three seeds, exporting the product of `x0` and `x1` in either operand order. The independent comparison found no recovery difference between A, B and C in these runs. PySR recovered more often than each Genetik configuration (24 wins, 0 losses, 27 ties in paired outcomes). PyOperon had 8 wins, 2 losses and 41 ties against each Genetik configuration.

This is a **configured-policy comparison**, not a matched-compute experiment. Full process-tree CPU across the 51 runs was 138 s (A), 127 s (B), 136 s (C), 5,875 s (PySR) and 2,451 s (PyOperon). PySR and PyOperon thus received and consumed substantially more per-search computation. The results establish a large recovery gap under the frozen policies, but do not isolate search quality from compute allocation.

## Frozen protocol and integrity

- Protocol SHA-256: `b7d75c01be5152ecd51bd8494c81fce09cbe5933384ca2a44f8b0b890103a15c`
- Genetik source revision: `cd0818bc04604df6aa29d09409dfd3d02efd9178`
- Execution gate revision: `6886d6034a0b4c38b2160fe320a023fb23861572`
- The matrix covers 15 workloads and 5 configurations. Each configuration has 51 workload–seed pairs, with two, three or five seeds per workload drawn from five seed IDs.
- The active ledger retained its nine historical reservations and charges. The approved ceiling was 282 lifetime invocations; all 282 were reserved and completed. Final gate verification returned `valid`.
- Cumulative ledger charges: **9,914.326 CPU s and 11,532.980 elapsed s**, within the authorized 18,000 CPU s and 25,200 elapsed s. The search-only receipt reconstruction below excludes non-search stages and historical charges.
- Production preflight: all 255 deterministic synthetic bindings passed exact independent scoring. Adapter qualification: 10 actual searches (all five configurations on historical and recent fixture schemas) passed the production qualification verifier.

The frozen scorer output and aggregate report were not edited. That aggregate has null process-tree CPU columns because its stage descriptor does not forward execution receipts. For this report, process-tree CPU and elapsed times were joined **offline** from ledger events and authenticated execution receipts. Each of the 255 search receipts matched its ledger hash, run ID and protocol; all timing values were present. The sanitized result files contain receipt hashes but no receipt paths, host paths or assessment prediction vectors.

## Recovery and failure counts

The [frozen scorer](../source/pipeline_stage.py) uses **normalized RMSE ≤ 1e-6** for historical and Feynman tasks. It divides the square root of held-out MSE by `max(1, sqrt(mean(y_train²)))`. Recent tasks use **held-out MSE ≤ 1e-4**. Numerical recovery alone does not establish mathematical equivalence. There were 218 independently scored exports and 37 unavailable or invalid exports.

| Configuration | Recovered | Scored exports | Invalid/unavailable | Process CPU (s) | Process elapsed (s) | Recoveries / CPU s | Median held-out MSE (scored) | Median normalized RMSE (scored) | Median nodes / depth | Median / max RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A — Genetik conventional | 3/51 | 46 | 5 | 137.753 | 167.596 | 0.0218 | 1.460e-2 | 0.1208 | 13 / 6 | 58.5 / 67.3 |
| B — Genetik + final refinement | 3/51 | 48 | 3 | 127.034 | 153.267 | 0.0236 | 1.547e-2 | 0.1202 | 13 / 6 | 58.3 / 67.5 |
| C — Genetik + refinement + constructive initialization | 3/51 | 48 | 3 | 135.685 | 163.700 | 0.0221 | 1.132e-2 | 0.1003 | 16 / 7 | 58.4 / 66.7 |
| PySR | 27/51 | 33 | 18 | 5,875.244 | 6,960.882 | 0.00460 | 7.470e-25 | 8.643e-13 | 25 / 8 | 881.0 / 906.9 |
| PyOperon | 9/51 | 43 | 8 | 2,451.060 | 2,858.101 | 0.00367 | 2.315e-3 | 0.0481 | 20 / 6 | 139.7 / 140.3 |

Invalid/unavailable means the scheduled run did not yield an export that could be verified and independently scored. It is not counted as mathematical recovery. By framework, Genetik A had 5 `invalid_export`, B 3 and C 3; PySR had 18 `invalid_export`; PyOperon had 8 `inconsistent_export`. Candidate runner outputs existed for all scheduled IDs, but these exports did not satisfy the verified/scored path. Process peak RSS is the maximum reported by each bounded process tree. Candidate counters are implementation-specific and not directly comparable: Genetik reported 57,041 / 51,956 / 53,529 candidate evaluations for A/B/C, PyOperon reported 5,148,701 native evaluations, and PySR exposes only Hall-of-Fame row count (not a native evaluation count). These are not treated as equivalent units or used for cross-framework throughput claims.

Node and depth medians include exports that failed verification. The error medians use only scored exports.

**Post hoc size diagnostic.** All 29 `invalid_export` expressions exceeded 25 nodes or depth 8 under the [evaluator](../source/independent_eval.py), which counts a unary sign as a node. Counting a sign directly on a numeric literal as part of the constant puts all 29 within both limits. This recount checks size alone. It cannot establish validity, prediction agreement or recovery. The eight PyOperon consistency failures are separate. All 37 remain failures in the frozen comparison.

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

- **B versus A:** no numerical recovery changes (0/0/51 paired wins/losses/ties). B had two fewer invalid exports and 10.7 fewer measured process CPU seconds overall, but these totals do not establish that refinement caused the difference. Its median held-out MSE was slightly higher than A's.
- **C versus B:** no recovery changes. C's median held-out MSE was lower overall, but its median expression was larger (16 vs. 13 nodes) and no recovery threshold changed. This is descriptive only.
- **C versus A:** no recovery changes. C had two fewer invalid exports and a lower median held-out MSE on scored exports, with 2.07 fewer process CPU seconds overall and a larger median expression.
- A, B and C each recovered Feynman I.12.1 on three seeds. Each had zero recoveries in the other 48 runs.

C's initializer succeeded in **15/51** searches, with two constructed expressions each (30 total), all five historical workloads × three seeds. It returned resource-limit fallback in **36/51**: every recent and Feynman search. Thus this result does not test successful constructive initialization on most of the composition-heavy or Feynman cases. All scheduled C searches remain in the primary denominator.

**Exploratory paired analysis.** B and C each scored 14 of the 15 historical searches. Different pairs failed, leaving 13 scored by both across five workloads. C had lower held-out MSE in all 13, with a median within-pair C/B MSE ratio of 0.001448. Neither configuration reached the historical threshold. This comparison excludes the two pairs with a missing score and has few seeds per workload.

In all 36 fallback pairs, B and C had identical exported expressions, training MSE, published generation counts, candidate evaluation counts, scoring status and held-out MSE where available. These pairs show how the fallback behaved. They cannot tell us how a successful construction would have performed.

## Equations and complexity

A few representative threshold successes (the complete per-run set is in `results/per-run-results.csv`):

- Genetik A/B/C, Feynman I.12.1: `x0 * x1` or `x1 * x0`, held-out MSE `3.736e-30`, 3 nodes, depth 2. This directly matches the reference product and is an exact mathematical recovery.
- PySR, mixed interaction seed 202612190101: `((x0 * 0.4) + sin(x1 * x0)) - ((x1 + x1) * 0.1)`, held-out MSE 0.
- PyOperon, mixed interaction seed 202612190102: `sin(((-5.385... * x1) * (-0.185... * x0))) - ((-0.4 * x0) - (-0.2 * x1))`, held-out MSE `3.98e-17`. It is numerically accurate; no exact equivalence claim is made for this exported expression.
- PySR, Feynman I.12.11 includes an expression that numerically recovers the target on assessment observations; expressions contain cancellations and small coefficients, so numerical agreement alone is not treated as proof.

![Recovery versus CPU](results/recovery-vs-cpu.png)

![Held-out accuracy versus expression size](results/accuracy-vs-complexity.png)

## Cost and framework configuration

The outer protocol allowed 30 CPU / 40 wall seconds for each Genetik run, 135 / 205 for PySR, and 65 / 90 for PyOperon. Adapter inner process deadlines were 36, 198 and 83 seconds respectively. The [dispatcher](../source/dispatch.py) passes the 52-second search setting to PySR and PyOperon. The [Genetik adapter](../source/run_genetik.cpp) sets a 12,000 training-loss-attempt cap under the process limits. The measured table above uses authenticated process-tree totals, which include startup and teardown. Summed process-tree elapsed is wall-clock accumulation across serial runs, not campaign wall duration.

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

The benchmark adapter used the Genetik core pinned to the post-PR #133 revision above, compiled with `g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread`, and A/B/C frozen search/fitting settings, with A no final refinement, B final refinement, and C the same refinement plus six-node/two-slot constructive provider. C's construction/fallback metrics above are from actual run outputs. Genetik operator vocabulary was bound in each workload's frozen run manifest; A/B/C grammar and settings were identical except the two requested features.

Training and assessment input bundles were distinct and bound in protocol manifests. Each framework selected candidates with training information only; the independent scorer evaluated exports on sealed assessment rows. Assessment values and predictions are not included in this repository evidence. The common independent evaluator verified grammar, domains, prediction count and independent errors. The frozen protocol binds one shared configuration per strategy; no post-outcome configuration changes are recorded.

## Interpretation and limitations

1. PySR led numerical recovery under this policy, especially on mixed interaction, multivariate interaction, sinusoidal, and Feynman I.13.12/I.12.11. Its CPU cost was roughly 42.6× Genetik A's and 2.4× PyOperon's in aggregate. Thus the outcome is evidence about the configured policies, not evidence that PySR is intrinsically more efficient at equal compute.
2. PyOperon outperformed Genetik on recovery count (9 vs. 3) but lost 8 exports to consistency checks. Its recovery advantage over Genetik was not statistically supported by the exact paired sign test (p=0.109) in this small matrix.
3. PR #132 refinement did not change recovery count here. PR #133 construction had successful construction only on historical workloads and did not add recoveries over B. It slightly reduced median test error across scored runs, while increasing expression size; that pooled difference is descriptive and includes differing export availability.
4. Genetik's principal measured weakness was structural recovery on mixed interaction and the two difficult Feynman laws. The runs do not establish whether the cause was structure generation, fitting, or lower search work. The constructor fallback rate is a concrete coverage limitation; the remaining mechanism attribution requires traces that this frozen production campaign did not collect.
5. The 37 invalid/inconsistent exports materially reduce score coverage. All remain failures in recovery counts. The 15 workloads, 51 workload–seed pairs per configuration, small within-workload seed counts, and single configured budget limit generalization and uncertainty claims. There was no genuinely matched-CPU execution and no recovery-versus-CPU curve.

## Engineering opportunities, ranked

1. **Make equation recovery more compute-efficient on interaction/composition and Feynman structures.** Evidence: Each Genetik configuration recovered 0/5 mixed-interaction and 0/10 I.13.12/I.12.11 runs, while PySR recovered 5/5, 3/5, and 5/5 respectively with a much larger measured CPU allowance. Cost is likely substantial; correctness risk is medium if search policy changes. This is the highest impact, but mechanism remains to be isolated.
2. **Reduce constructive-initializer fallback on larger/dimensional workloads.** Evidence: C fell back in 36/51 runs, all recent and Feynman runs; the 64 MiB limit is frozen. A targeted memory/work profile followed by a matched-compute qualification would distinguish safe efficiency from changing construction behavior. Correctness risk is low for buffer reuse, higher for altered screening.
3. **Improve export consistency and candidate availability in competitor adapters/reporting.** Evidence: 26/102 competitor exports were invalid/inconsistent. This improves valid comparisons and repeatability rather than Genetik search quality, and should not be mistaken for an algorithmic recovery gain. Risk is moderate because equation semantics/export parity must remain strict.

### Recommended next experiment

Measure Genetik budget scaling on mixed interaction, nested composition and the three Feynman tasks. Predefine absolute process-tree CPU targets per workload and verify actual consumption, including whether the loss-attempt cap binds early. A 1×, 4× and 16× sweep of Genetik A's median CPU measures scaling. On mixed interaction, 16× is about 22.1 s versus measured medians of 50.0 s for PyOperon and 121.0 s for PySR. A comparison at PyOperon's CPU point requires an explicit additional target. Use prior competitor results as descriptive references.

Retain the data, grammar and scoring rules. Trace structure discovery and fitting in separate diagnostic runs. The proposed success criteria at the PyOperon CPU point are a gain of at least 20 percentage points in recovery over the original A on the difficult set, no loss on I.12.1, lower held-out error and at most 25% growth in median node count. Test the initializer separately on workloads where it actually constructs candidates. Repeating B versus C only on fallback workloads cannot isolate its contribution.

## Reproduction and files

Run `python3 -B research/competitive_benchmark_post_pr133_20261219/analysis/check_public_results.py` from the repository root to reproduce the counts, comparisons against A, CPU totals and exploratory diagnostics from the public CSV. The printed 1e-4 normalized RMSE sensitivity is a hypothetical alternative for historical and Feynman tasks only. This check uses reported errors and cannot authenticate private receipts or recompute predictions.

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
