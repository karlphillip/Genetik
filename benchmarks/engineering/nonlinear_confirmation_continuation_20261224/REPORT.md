# Nonlinear full-pool continuation: results and decision

This is the bounded continuation of the frozen synthetic screen in [`nonlinear_full_pool_replay_20261224/PLAN.md`](../nonlinear_full_pool_replay_20261224/PLAN.md). It is not a production change or a new uninterrupted 80-dataset confirmation. All earlier records, charges and the failed wrapper remain preserved. The continuation uses only the one previously paused ID's saved trace/pair output plus IDs 2026129528–2026129540; it does not retry the failed ID 2026129401 or rerun prior completed searches.

## Decision

**Formal acceptance is inconclusive, and this result is not sufficient for production integration.** The scheduled denominator is 80. There are 79 observed primary paired datasets because ID `2026129401` remains a missing operational outcome under the frozen no-retry rule. The addendum explicitly permits the final fixed-work acceptance decision only with complete coverage. The missing ID is retained as a paired failure/tie for numerical count sensitivity, but cannot be treated as observed evidence or imputed as an invalid mathematical prediction.

Among the records that were executed, full-pool selection has a large advantage over top-32 selection in both workload families. All six numerical gates are satisfied on observed outcomes (including the no-overrun gate), and the missing-as-infinity wider-error sensitivity also favors full-pool selection. That does not remove the frozen coverage condition. No equation was proved mathematically equivalent by the interval checker; numerical recoveries here mean only joint binary64 training and interpolation MSE at or below the stated threshold.

## Provenance and frozen method

- Reference task commit: `73d2a8c3a039856c1d7bd3b2a5d32b432c2354d4`.
- Original result branch: `investigation/nonlinear-full-pool-results-20261224` at `16691cc39b17a673a8d580285fee03c08d7d4514`.
- The original raw archive object was verified against Git blob `3b112988ffa2c9efd819721b70a4367558a5d6e9`; SHA-256 `4832471acb3ca66f155b90ec1ad765a4126b12244635bcd1640fc7de464d9cfb`.
- Trace/source revision: `fec7d48342e081314035a360cc64a17eaf7210b6`. The strict-FP optimized binaries were rebuilt from the pinned source; the existing nonlinear-refit contracts passed.
- The original 40 IDs per family, samplers, 128 training and 256 interpolation rows, 256 wider assessment rows, grammar, limits, eight slots per generation, fitting cap, pairing, arm order and six-second process-CPU ceiling are unchanged. The wider assessment observations were not used by construction, fitting or selection.
- Primary endpoint: both training and interpolation MSE `<= 1e-12`; full eligible feature pool `SdivScale` versus top-32 `SdivScale`. The same ordinary trace is shared by the two arms. Fixed-work uses the frozen 20 generations, eight slots/generation and 128-loss-attempt fit cap. CPU-capped refits retain their frozen caps. Both endpoint records were independently rescored.
- The failed 2026129401 wrapper remains in `failures.tsv`, with no retry. The saved 2026129527 trace and pair screens were validated and reused; only its four previously unstarted refits were run. IDs 2026129528–2026129540 each received their frozen trace, pair screen and refits exactly once.

## Primary results

A missing pair is counted as a failure for each arm in the scheduled hit total, and as a tie in the paired table because neither arm has an observed successful outcome. Missing and invalid predictions are separately reported. The confidence interval is the frozen conservative exact paired risk-difference interval: exact Clopper–Pearson inversion for discordance and conditional win share, both at 97.5%, transformed as `q * (2*theta - 1)` with Bonferroni coverage.

### CPU-capped policy

| Family | Scheduled / observed | Full / top-32 hits | Full wins / losses / ties | Net | Two-sided exact p | Conservative paired 95% risk-difference interval | Invalid interpolation, full / top-32 | Invalid wider, full / top-32 | Observed median wider MSE, full / top-32 | Missing-as-∞ / zero floor ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Log/radical | 40 / 39 | 38 / 8 | 30 / 0 / 10 | +30 | 1.8626e-9 | [0.4119, 0.8860] | 0 / 0 | 0 / 0 | 4.0051e-22 / 1.7432e-4 | 2.44e-18 |
| Exponential product (3 vars) | 40 / 40 | 22 / 6 | 16 / 0 / 24 | +16 | 3.0518e-5 | [0.1202, 0.5884] | 0 / 2 | 0 / 5 | 4.0753e-19 / 2.6790e-2 | 1.52e-17 |
| **Pooled** | **80 / 79** | **60 / 14** | **46 / 0 / 34** | **+46** | **2.8422e-14** | **[0.3632, 0.6990]** | **0 / 2** | **0 / 5** | **1.0999e-21 / 5.7656e-4** | **2.04e-18** |

Medians in the table are observed-only. The sensitivity ratio assigns `+infinity` to the missing full-pool wider score and zero to the missing top-32 score, then applies the preregistered `1e-12` denominator floor. The full-pool wider-error median is far below the top-32 median in both families; the unobserved ID cannot reverse the floor-ratio guardrail.

### Fixed-work policy

Fixed-work recovery counts, exact paired p-values and all observed error/invalidity outcomes are identical to the CPU-capped rows above. Every completed fit reached its endpoint within the cap. The maximum measured per-arm total was 3.372 CPU seconds for log/radical and 3.714 seconds for exponential product, below six seconds. Median total process CPU was:

| Family | Full median / p90 / max CPU s | Top-32 median / p90 / max CPU s |
|---|---:|---:|
| Log/radical | 1.980 / 2.939 / 3.372 | 1.867 / 2.846 / 3.298 |
| Exponential product (3 vars) | 2.106 / 3.069 / 3.714 | 1.917 / 2.923 / 3.531 |

Thus the full-pool advantage did not depend on the CPU-capped stopping rule. Actual compute was below the ceiling; the unused portion is not counted as consumed work. The original task charge of 1,200.288636 CPU seconds remains untouched and separate. The continuation meter records 45.333249 CPU seconds and 44.407905 elapsed seconds, inclusive of its conservative four-second pre-meter charge. Stage child CPU was 7.099 seconds for traces, 21.517 for pair screens, 4.700 for refits, 0.800 for independent scoring, 3.501 for interval witnesses and 0.571 for validation; the balance is wrapper/orchestration and charged pre-meter work. Maximum sampled child RSS across retained and new process records was 17,172 KiB.

## Thresholds, model size and work

| Family / arm | Joint train+interpolation hits at 1e-4 | 1e-6 | 1e-8 | 1e-12 | Joint endpoint plus wider MSE <= 1e-12 |
|---|---:|---:|---:|---:|---:|
| Log/radical full | 39 | 39 | 38 | 38 | 38 |
| Log/radical top-32 | 38 | 11 | 8 | 8 | 8 |
| Exponential product full | 27 | 23 | 22 | 22 | 22 |
| Exponential product top-32 | 9 | 6 | 6 | 6 | 6 |
| Pooled full | 66 | 62 | 60 | 60 | 60 |
| Pooled top-32 | 47 | 17 | 14 | 14 | 14 |

For the 79 observed selected primary expressions per arm, both full and top-32 have median 17 nodes and maximum 25 nodes. The full-pool p90 is 19 nodes, versus 21.2 nodes for top-32. No complexity increase is apparent in the full-pool selected models.

The original trace contains 40 traces in each family, with 1,008 median and 40,320 total candidate evaluations per family. All traces completed the frozen 20 generations. Evolutionary loss attempts summed to 551,968 (log/radical) and 605,491 (exponential product). None of the 80 ordinary evolutionary winners met even the joint `1e-4` threshold. One ordinary winner had invalid interpolation and one had invalid wider predictions in log/radical; exponential product had one invalid wider prediction.

Across the paired full/top-32 primary refits, full-pool fit work totals were 1,809 loss attempts, 931 Jacobians, 1,000 linear solves and 78 fits for log/radical; and 5,029 loss attempts, 2,194 Jacobians, 3,183 linear solves and 80 fits for exponential product. Top-32 totals were respectively 2,308 / 1,120 / 1,653 / 78 and 6,355 / 2,771 / 4,389 / 80. Per-policy pair work considered 5,868,905 log/radical and 9,312,875 exponential-product pair opportunities with the full pool, versus 388,714 and 396,800 after top-32 selection. The largest eligible feature counts were 335 and 380, and the largest retained pair-vector storage was 1,342,680 and 1,728,240 bytes. Detailed stage, rank, slot-status and fit-stop records are in `analysis/summary.json` and the raw archive.

## Random control and ordinary evolution

The frozen secondary `SrandDivScale` arm uses the full feature pool and the same fixed-work fit path; only the full-policy diversity/selection of components is random-diverse as specified in the original plan. It is not an all-random equation generator.

| Family | Full `SdivScale` versus random-diverse: wins / losses / ties | Net | Exact paired p |
|---|---:|---:|---:|
| Log/radical | 1 / 0 / 39 | +1 | 1.0 |
| Exponential product (3 vars) | 6 / 0 / 34 | +6 | 0.03125 |

This secondary comparison is exploratory and does not replace the primary top-32 test. It suggests the full-pool result is not explained entirely by selecting from more candidate pairs: the systematic full policy is better than the random-diverse policy on six exponential-product outcomes but almost tied on log/radical. For the random-diverse comparisons, the conservative 95% paired intervals are `[-0.1455, 0.1492]` and `[-0.0117, 0.3200]`, respectively; the latter still has a raw exact p-value of 0.03125 and must be interpreted as secondary among multiple policy analyses.

Ordinary evolution is a distinct source and remains weak on these trajectories: 0/40 joint `1e-4` hits in each family. It must not be conflated with post-search assembled/refit candidates.

## Wrong-law controls and mathematical identity

The family-specific wrong-law controls were scored after the training-selected candidate set was frozen and were never eligible for search or selection. For log/radical, the control had 0/40 joint hits even at `1e-4`; median training/interpolation/wider MSE was 0.1481 / 0.1384 / 0.4104. For exponential product, its first-order exponential approximation passed joint `1e-4` in 27/40 but 0/40 at `1e-6`, `1e-8` or `1e-12`; median training/interpolation/wider MSE was 1.9535e-5 / 1.1669e-5 / 0.0038729. This illustrates why loose numerical recovery is not structural discovery.

All 1,187 present candidate records were independently rescored against their retained training, interpolation and wider rows. Raw-versus-independent score differences stayed within the frozen absolute `1e-24` or relative `1e-12` tolerance, and no primary threshold label changed. Maximum absolute differences were 5.2042e-18 (training), 0 (interpolation) and 2.3392e-13 (wider).

The interval witness checker produced 1,186 counterexamples (mathematically disproved identities) and one unresolved case; it proved zero identities. The unresolved record is ordinary evolutionary candidate `2026129521/ordinary/evolution`, for which the checker reported no supported evaluation. The other ordinary candidates and all assembled candidates/control expressions were disproved. The checker is a one-sided real-function identity check: interval separation disproves identity, while lack of separation is unresolved. It does not establish exact binary64 execution equivalence. Numerical score agreement is likewise not a proof.

Representative full-pool outputs show approximate recovery of the generating form, not proof:

- Log/radical ID `2026129402`, selected assembled candidate: `((0.78527771811580094 + (0.60246526126262578 * sqrt((x1 - (-1.1999999976809368))))) + (0.38119535895634765 * log((x0 + 1.0999999996195788))))`; training/interpolation/wider MSE `1.03e-23 / 4.55e-23 / 4.82e-22`.
- Exponential-product ID `2026129502`, full-pool `SdivScale`: `((2.949935886829532e-10 + ((-0.65558059635188337) * sin((x2 * (-0.57712789301145606))))) + (0.35013371569324619 * exp(((x1 * x0) * 0.30715314788788239))))`; training/interpolation/wider MSE `1.17e-24 / 4.22e-25 / 3.03e-23`.

Both candidates were interval-disproved. They are numerical fits whose apparent operator structure is target-like; the evidence does not justify calling them exact generating-equation recoveries.

## Frozen gate assessment

| Frozen gate | Observed evidence | Status |
|---|---|---|
| At least 12 net additional hits | +46 scheduled-denominator full vs top-32 | Meets on observed data; missing pair treated as two misses |
| Exact paired test p < 0.05 | `2.8422e-14` | Meets on observed data |
| No net loss in either family | +30 log/radical; +16 exponential product | Meets on observed data |
| No family increase in invalid interpolation/wider scores | Full 0/0; top-32 log 0/0, exponential 2/5 | Meets on observed data |
| Wider median no more than 10% worse with `1e-12` floor | Full medians substantially lower; worst missing sensitivity ratio `2.04e-18` | Meets on observed data |
| No per-run 6.0 CPU-second breach | Maximum 3.714 seconds | Meets on observed data |
| Complete scheduled coverage, required by continuation addendum before final fixed-work acceptance | 79/80; `2026129401` remains missing | **Not met; formal acceptance inconclusive** |

The original plan's six scientific gates were not modified. The separate coverage qualification prevents promoting the observed table to a pass or changing the no-retry disposition. Do not start a replacement dataset or new search under this study.

## Reproduction and files

See [`README.md`](README.md) for reproduction. `continuation-raw.tar.gz` contains the new/continued raw work directory, process accounting, score and witness records, wrapper test outputs and a copy of the exact summary. The earlier raw archive remains unchanged under the preceding result branch and is not duplicated into this archive. `summarize_continuation.py` safely extracts and reconciles that archived evidence when regenerating the summary.

The earlier audit's historical 65-record result, 1,200.288636-second charged accounting and all old evidence remain intact. The continuation is reported separately; there is no attempt to revise or retroactively aggregate the prior unknown true total CPU.
