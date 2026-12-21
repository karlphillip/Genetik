# Resource-efficient constructive initializer qualification

## Decision

The prototype met the frozen qualification criteria on this synthetic confirmation set. It is suitable for a focused, opt-in production PR, subject to independent review. This is evidence for the tested two-variable families and resource envelope; it is not evidence of general multivariate support or superiority to other symbolic-regression systems.

The prototype adds useful six-node constructive candidates on the four tested two-variable families and improves the frozen mixed-interaction numerical-threshold count under the same 10-second public-API process-CPU cap. It does not construct on the tested three- and five-variable workloads: it returns the documented `resource_limit` fallback before feature materialization. The ordinary search then proceeds. The numerical count is not evidence that the target equation was discovered: the new negative control in this revision passes the same `1e-4` threshold on all 40 mixed datasets with a different expression.

## Frozen design and qualification set

The source base was `9ad6f5d21f4142f2928ecf7a1a70624696b0ce38`. The prototype is the preserved implementation from `investigation/constructive-resource-20261220` commits `75847ad0` and `8321d87b`. Search settings and thresholds were frozen in [CONFIRMATION_PLAN.md](CONFIRMATION_PLAN.md). A first 170-dataset pass was retained as a budget-supervisor pilot because generation-boundary stopping overshot the 10-second CPU cap by as much as 0.26 seconds. The corrected pass changed only the stop margin from 0.35 to 0.8 seconds and used entirely fresh seed ranges; see [CONFIRMATION_PLAN_V2.md](CONFIRMATION_PLAN_V2.md). The pilot was excluded from all acceptance analysis.

The corrected pass ran 510 searches (170 independent training/test dataset pairs × A/B/C) through public `symbolicRegression()`, using one strict-FP optimized process at a time. Training rows alone were passed into search, fitting, initialization, and model selection. Test rows were scored after the public search returned. The paired dataset/search/init seed ranges are recorded by `run_confirmation_v2.py`; the raw per-run file is `results/fresh_confirmation_10cpu_v2.tsv`.

Workloads used 128 training and 512 held-out rows except the five-variable Feynman-shaped guardrail, which used 512 training and 512 held-out rows. Variable counts: mixed 2; log/radical 2; polynomial 3; transcendental 2; fitted compound 2; nested composition 3; nonlinear product 3; Feynman-shaped 5. All use the frozen strict binary64 grammar (`+,-,*,/,sin,cos,exp,log,sqrt`) and the workload-specific input intervals in `qualification_driver.cpp`.

A uses ordinary search and final refinement. B uses the released constructor and final refinement. C uses the resource prototype with the same final refinement. The constructor remained opt-in. The total child process CPU target included initialization, evolution, fitting, and refinement. No child exceeded 10 CPU seconds; maximum was 9.979528 seconds. Maximum recorded outer elapsed was 9.993274 seconds. Search budget stop occurs at a generation boundary, so the 0.8-second safety margin was fixed before confirmation to account for the remainder of a generation/refinement. No completed invocation was discarded or rerun.

## Primary result

Numerical recovery requires both training and held-out MSE ≤ `1e-4`; this is not proof of symbolic equivalence.

| Workload | A joint recovery | B joint recovery | C joint recovery | C–A paired wins/losses | Exact McNemar p | C-only probability among discordant pairs, exact 95% CI |
|---|---:|---:|---:|---:|---:|---:|
| Mixed interaction (n=40) | 27/40 (67.5%; CP95% 0.509–0.814) | 26/40 | 40/40 (100%; CP95% 0.912–1.000) | 13 / 0 | 0.000244 | 0.753–1.000 |
| Log/radical (n=30) | 4/30 | 4/30 | 7/30 | 6 / 3 | 0.507813 | 0.299–0.925 |
| Polynomial (n=20) | 5/20 | 5/20 | 5/20 | 0 / 0 | 1.000000 | — |
| Transcendental (n=20) | 19/20 | 19/20 | 20/20 | 1 / 0 | 1.000000 | 0.025–1.000 |
| Fitted compound (n=20) | 3/20 | 3/20 | 3/20 | 2 / 2 | 1.000000 | 0.068–0.932 |
| Nested composition (n=20) | 0/20 | 0/20 | 0/20 | 0 / 0 | 1.000000 | — |
| Nonlinear product (n=10) | 2/10 | 2/10 | 2/10 | 0 / 0 | 1.000000 | — |
| Feynman-shaped 5-variable (n=10) | 0/10 | 0/10 | 0/10 | 0 / 0 | 1.000000 | — |

The C-vs-A mixed result passes the predeclared numerical-threshold requirement: +13 net cases, at least +8, and two-sided exact McNemar p < 0.05. C also gains three log/radical threshold cases. No workload has a net C-vs-A threshold-count loss. C-vs-B mixed is 14 wins and 0 losses (p=0.000122); B-vs-A is 0 wins and 1 loss (p=1.0), consistent with B’s six-node resource fallback plus small fixed-CPU timing variation. The negative control below shows that this outcome cannot be interpreted as symbolic equation discovery.

The exact per-arm recovery confidence intervals, paired counts, and all individual scores are in `results/fresh_confirmation_summary_v2.tsv` and `results/fresh_confirmation_paired_v2.tsv`. Empty optional TSV fields use the explicit `-` marker so evidence files remain whitespace-clean; the CSV/TSV reader treats it as no error / no equation text. Marginal intervals are exact Clopper–Pearson; paired significance uses two-sided exact McNemar. These are workload-specific results; no pooled significance claim is made.

## Error, time, and complexity

Median test MSE / median child process CPU / median nodes:

| Workload | A | B | C |
|---|---|---|---|
| Mixed | 1.354e-5 / 9.315 s / 24 | 1.354e-5 / 9.323 s / 24 | 1.205e-5 / 9.315 s / 25 |
| Log/radical | 1.726e-4 / 9.308 s / 22.5 | 1.726e-4 / 9.316 s / 22.5 | 2.131e-4 / 9.264 s / 17 |
| Polynomial | 1.028e-3 / 9.328 s / 26.5 | 1.028e-3 / 9.333 s / 26.5 | 1.028e-3 / 9.341 s / 26.5 |
| Transcendental | 5.027e-5 / 9.311 s / 25.5 | 5.027e-5 / 9.340 s / 25.5 | 4.853e-5 / 9.281 s / 16 |
| Fitted compound | 1.461e-4 / 9.302 s / 24.5 | 1.461e-4 / 9.326 s / 24.5 | 1.176e-4 / 9.287 s / 17 |
| Nested composition | 1.665e-3 / 9.334 s / 29 | 1.665e-3 / 9.328 s / 29.5 | 1.616e-3 / 9.322 s / 29.5 |

The log/radical median held-out MSE is 23.5% higher for C than A despite 7 vs 4 recovered cases. This family had only four A recoveries under the joint training-and-test definition, so it did not meet the frozen ≥5 baseline-recovery trigger for the 10% median-MSE guardrail. The absolute medians differ by 4.45e-5; the result is reported as an unfavorable accuracy shift, not hidden by the additional threshold recoveries. On the other family meeting that guardrail (transcendental, 19 A recoveries), C’s median held-out MSE is about 3.5% lower. Mixed median error improves about 11.0%; complexity rises by one node at the median. No material complexity regression was observed on other workloads.

The fixed process-CPU budget makes runtime totals similar by design. On mixed, C uses a median 4,848 candidate evaluations versus A’s 5,640 (−14.0%) and still has +13 recoveries. C spends a median 1.188 seconds in the constructor, while A/B spend none. This is about 12.8% of C’s median total CPU; the constructor’s work is not free. Median fitting-loss attempts are 171,293 for C versus 199,986 for A on mixed because the total CPU limiter stops search earlier after construction. Final refinement stayed in the same configured policy for all arms.

Full training/test MSE distributions, initial candidate score, time to training threshold, candidate evaluations, fitting work, generation counts, unpublished work, expression text, CPU, elapsed, and peak RSS are retained in the raw TSV and summary TSV.

## Initialization and resource envelope

C had 110 successful initializations out of 170: all mixed (40), log/radical (30), fitted compound (20), and transcendental (20) two-variable cases. It returned `resource_limit` for all 20 polynomial and 20 nested three-variable cases, all 10 nonlinear-product three-variable cases, and all 10 five-variable Feynman-shaped cases. Each successful two-variable initialization returned two expressions. There were no partial-expression batches on resource fallback.

Two-variable initializer CPU medians were mixed 1.188 s, log/radical 1.306 s, fitted compound 1.186 s, and transcendental 1.170 s. These all meet the ≤2 s criterion. Median work was 91.15M, 94.91M, 91.20M, and 91.15M units respectively, below the 100M cap.

| Fixture | Variables × training rows | Result | Feature workspace estimate | Retained feature bytes | Constructor CPU | sampled process RSS |
|---|---:|---|---:|---:|---:|---:|
| Mixed | 2 × 128 | two expressions, `bounded_pair_sampling` | 49,900,240 B (47.59 MiB) | 46,597,824 B | 1.183 s | 53,870,592 B |
| Log/radical | 2 × 128 | two expressions, `bounded_pair_sampling` | 64,939,840 B (61.93 MiB) | 62,238,048 B | 1.315 s | 69,746,688 B |
| Nested | 3 × 128 | `resource_limit` before materialization | 133,097,984 B (126.93 MiB) | 0 B | <0.001 s | 3,538,944 B |
| Feynman-shaped | 5 × 512 | `resource_limit` before materialization | 1,183,133,952 B (1,128.32 MiB) | 0 B | <0.001 s | 3,407,872 B |

The 64 MiB limit applies to the constructor’s feature-workspace estimate, not total process RSS. Total sampled RSS includes the process’s other allocations. The five-variable estimate is the raw conservative feature workspace size; enumeration-count/work bounds also reject before materialization. The 3-variable fixture exceeds the workspace allowance. These results explicitly do not claim multivariate constructor support.

Separate allocation instrumentation for the candidate showed cumulative (not simultaneously live) allocation totals of 758,959 allocations / 194,582,460 bytes for mixed and 761,019 / 194,123,383 bytes for log/radical. These counts include temporary containers and repeated candidate/feature operations; they are not peak memory. Allocation instrumentation was excluded from headline timings. Stage CPU on the representative mixed fixture: feature generation 0.072 s, feature evaluation 0.392 s, pair construction/sampling 0.175 s, screening/materialization 0.496 s (total 1.183 s). Log/radical: 0.073, 0.580, 0.100, and 0.511 s (total 1.315 s). The largest stage is feature prediction evaluation or screening depending on input family.

## Differential and compatibility checks

The differential matrix tested 240 cases over node limits 2–6, 64/128/512 rows, eight workloads, and two deterministic seeds; another 64 cases used two restricted grammars. The released implementation returned a nonempty successful batch in 118 general-matrix cases. The prototype returned a nonempty successful batch in 200 cases (142 `success`, 58 `bounded_pair_sampling`). Every one of the 118 overlapping successful cases emitted identical ordered expressions and selected feature/product hashes. All 64 restricted-grammar cases were successful in both versions and identical. Thus all 182 old-success cases across both matrices were exact; no formerly successful case fell back in the tested matrix. The 82 additional nonempty batches are expanded eligibility where the old preflight rejected the feature workspace or conservative work estimate. Pair-sampling order, repeated-draw multiplicity, deterministic tie-breaking, and local initializer RNG state matched on overlapping cases. The candidate adds honest work charges for actual candidate/row work; e.g., four-node mixed accounting is about 19.02M versus 15.89M units in the released version while ordered candidates remain identical.

A fixed-work public API differential with the constructor disabled compared old and candidate binaries on five workloads using the same seeds and 12,000 combined loss attempts. Expressions, fitnesses, work counters, candidate/evaluation and generation counts, stop reason, and RNG-state hash were identical in every case. The RNG hash was stable between builds; wall-time fields are expected to differ. For enabled common-success cases, four workload fixed-work runs returned identical final expression, fitness, work/evaluation counts, and RNG state; only the intentionally corrected constructor `workUnits` and timing fields differed. In fallback cases the candidate starts from ordinary random initialization and the search remains valid.

The candidate preserves the public 64 MiB feature-workspace, 100M work, feature-count, and pair limits; it does not raise them. It changes conservative accounting and avoids materializing a quadratic pair universe. Direct pair sampling retains the prior sampling method for overlapping successful cases. Resource-fallback decisions are visible in provider status and work counts.

## Test and sanitizer status

- Optimized Release: constructor contracts, multi-translation-unit link, public quickstart, fitting, symbolic regression, final refinement, symbolic selection, and concurrency: 8/8 pass.
- ASan/UBSan and TSan: a bounded two-thread provider smoke using the same grammar-checking API passed under each sanitizer with identical outputs and no reports.
- Full initializer contract executable under unoptimized ASan/UBSan exceeded its existing 120-second CTest timeout without a sanitizer report; an optimized sanitizer build also made the full high-work contract impractical in this environment. The full contract did pass in optimized Release. This is recorded as a sanitizer-runtime limitation; the small concurrent sanitizer smoke is the completed sanitizer check.
- `git diff --check` passes.

## Reproduction

From the repository root at the base revision plus this candidate:

```bash
cmake -S . -B /tmp/genetik-constructive-release -DCMAKE_BUILD_TYPE=Release -DGENETIK_BUILD_TESTS=ON
cmake --build /tmp/genetik-constructive-release --target genetik_fitting_tests genetik_symbolic_tests genetik_final_refinement_tests genetik_symbolic_selection_tests genetik_concurrency_tests genetik_constructive_initializer_tests genetik_constructive_initializer_multi_tu genetik_constructive_initializer_quickstart -j2
ctest --test-dir /tmp/genetik-constructive-release --output-on-failure -R 'genetik_(fitting_contracts|symbolic_contracts|final_refinement_contracts|symbolic_selection_contracts|concurrency_contracts|constructive_initializer_(quickstart|contracts|multi_translation_unit))'
benchmarks/engineering/constructive_resource_qualification_20261221/build_benchmark_binaries.sh
GENETIK_QUAL_OLD_BINARY=/tmp/constructive_qual_old_v2 GENETIK_QUAL_NEW_BINARY=/tmp/constructive_qual_new_v2 GENETIK_QUAL_OUTPUT=/tmp/constructive-confirmation.tsv python3 benchmarks/engineering/constructive_resource_qualification_20261221/run_confirmation_v2.py
GENETIK_QUAL_OUTPUT=/tmp/constructive-confirmation.tsv python3 benchmarks/engineering/constructive_resource_qualification_20261221/analyze_confirmation_v2.py
```

The full confirmation run is intentionally long (510 serial public searches, each bounded at 10 process-CPU seconds). The checked-in raw and summary records are the source for this report. For constructor allocation records, compile `qualification_driver.cpp` using the same strict-FP flags and `-DGENETIK_ALLOCATION_PROBE`, then invoke its `construct` mode with the documented default caps and seeds from the `constructor_*.tsv` filenames/records.

## Limitations

The result qualifies an opt-in initializer on these synthetic distributions and strict-FP build, not arbitrary regression datasets. The constructor falls back on the tested 3- and 5-variable cases; its success should not be described as general multivariate support. Log/radical has a higher median held-out MSE even while threshold recoveries increase. The fixed CPU comparison is a process-CPU-capped comparison, not a fixed-loss comparison; C performs fewer evolutionary evaluations because initialization consumes CPU. No symbolic equivalence claim is made from the MSE criterion.

## Numerical threshold sensitivity and a mixed negative control

The frozen recovery rule remains joint training and held-out MSE ≤`1e-4`. Recounting the retained V2 rows at stricter joint thresholds shows that these counts are a numerical tolerance classification, not a count of equation discovery:

| Workload | Arm | ≤`1e-4` | ≤`1e-6` | ≤`1e-8` | ≤`1e-12` |
|---|---:|---:|---:|---:|---:|
| Mixed | A | 27/40 | 0/40 | 0/40 | 0/40 |
| Mixed | B | 26/40 | 0/40 | 0/40 | 0/40 |
| Mixed | C | 40/40 | 1/40 | 1/40 | 1/40 |
| Log/radical | A | 4/30 | 0/30 | 0/30 | 0/30 |
| Log/radical | B | 4/30 | 0/30 | 0/30 | 0/30 |
| Log/radical | C | 7/30 | 5/30 | 5/30 | 5/30 |
| Polynomial | A/B/C | 5/20 each | 3/20 each | 2/20 each | 1/20 each |
| Transcendental | A/B | 19/20 each | 1/20 each | 0/20 | 0/20 |
| Transcendental | C | 20/20 | 0/20 | 0/20 | 0/20 |
| Fitted compound | A/B/C | 3/20 each | 0/20 | 0/20 | 0/20 |
| Nested | A/B/C | 0/20 | 0/20 | 0/20 | 0/20 |
| Nonlinear product | A/B/C | 2/10 each | 0/10 | 0/10 | 0/10 |
| Feynman-shaped | A/B/C | 0/10 | 0/10 | 0/10 | 0/10 |

For the mixed target `0.4*x + sin(x*y) - 0.2*y`, the deliberately incorrect expression `0.4*x + x*y - 0.2*y` was evaluated independently on the exact 40 retained training/test dataset pairs (same C++ `mt19937_64` input-generation seeds, no search reruns). It meets the frozen joint MSE ≤`1e-4` rule on 40/40 pairs; maximum held-out MSE is `5.42126e-5` and mean held-out MSE is `3.79881e-5`. Thus much of the original 40/40 mixed “recovery” result can be achieved by a mathematically different small-domain approximation. This does not invalidate the frozen numerical acceptance rule or measurements, but it does invalidate interpreting those counts by themselves as equation discovery or symbolic recovery. No exact symbolic-equivalence claim is made for any arm.

The V2 plan prose had a dataset-count typo: its run driver and retained evidence use 30 log/radical pairs, giving 170 pairs / 510 arm runs. The plan is corrected in this revision; no records or acceptance thresholds changed.

## PR #140 resource-bound correction and qualification replay

The workspace regression was caused by the live `Feature` vector growing while its base feature prediction vectors were retained: the first product append could reallocate the shell array from 28,950 to 57,900 elements. The corrected path reserves all possible base and retained-product `Feature` slots before evaluating features, checks the capacity addition, and includes the still-live expression/node/prediction data and later pair, beam, model, key, and scratch storage in preflight. It does not raise the 64 MiB limit. The four-variable, 195-row, six-node fixture now returns `resource_limit` before feature materialization and the public API continues with the documented fallback.

The work regression omitted retained products from the three-term beam expansion scan and undercounted the one-term product coefficient-placement/intercept combinations. Preflight now charges all base and retained-product features for the expansion, and the maximum six placements by three intercept orientations for product features at each fit arity. The 2-variable/128-row, pool-32, retained-products-96, beam-1, 1,650,000-unit case now falls back before construction. The public API returns normally, reports `resource_limit`, and never receives work above the cap. A 1,750,000-unit boundary case also remains within the allowance. Saturating work arithmetic avoids overflow in the reported accumulator.

Because the corrected conservative work bound caps the number of sampled pairs, it does change the number of pair proposals. The ordered feature pool and its hash remained unchanged in constructor comparisons. The product-pair hash changed for the log/radical and fitted-compound representative probes; top constructed equations were identical in those probes. The full 170-run C-arm replay below is therefore reported separately; the original V2 archive is preserved byte-for-byte.

| Workload | Original C recoveries | Corrected C recoveries | Paired held-out MSE wins / losses / ties | Changed final expressions | Median process CPU, old → corrected (s) |
|---|---:|---:|---:|---:|---:|
| Mixed | 40/40 | 40/40 | 2 / 2 / 36 | 4/40 | 9.302 → 9.334 |
| Nested | 0/20 | 0/20 | 0 / 2 / 18 | 2/20 | 9.317 → 9.343 |
| Polynomial | 5/20 | 5/20 | 0 / 1 / 19 | 1/20 | 9.336 → 9.312 |
| Transcendental | 20/20 | 20/20 | 0 / 0 / 20 | 0/20 | 9.267 → 9.300 |
| Log/radical | 7/30 | 7/30 | 0 / 1 / 29 | 1/30 | 9.248 → 9.248 |
| Fitted compound | 3/20 | 3/20 | 0 / 0 / 20 | 0/20 | 9.275 → 9.279 |
| Nonlinear product | 2/10 | 2/10 | 1 / 0 / 9 | 1/10 | 9.287 → 9.320 |
| Feynman-shaped | 0/10 | 0/10 | 0 / 0 / 10 | 0/10 | 9.543 → 9.484 |

Across all 170 pairs, the numerical recovery count was unchanged (77/170); three corrected runs had lower held-out MSE, six had higher held-out MSE, and 161 were ties under the comparison's numerical tie tolerance. The largest absolute held-out MSE change was `2.80e-4` on a non-recovered nested case; all recovery classifications remained unchanged. The corrected replay uses the same fixed datasets, search seeds, initializer seeds, strict-FP optimized driver and 10-second process-CPU target. Full per-run corrected records are in `results/corrected_c_public_replay.tsv`; paired summary is in `results/corrected_c_replay_comparison.tsv`. The original V2 rows remain in `results/fresh_confirmation_10cpu_v2.tsv`.

The supplied standalone `Genetik-PR140-review.cpp` was not present in the checkout or accessible local paths during this run. The durable tests reproduce the stated workload dimensions and resource settings, including the public API fallback paths. Independent review is asked to execute both these tests and the reviewer-supplied reproducer if it is made available.
