# Protecting two nonlinear refit starts

I rechecked the [five-arm archive](https://github.com/karlphillip/Genetik/tree/99590a81a35dcda978ef552615bf811536f96e1a/benchmarks/engineering/nonlinear_domain_selection_20261225) and found two different reasons for its four losses. The comparison below is exploratory and uses the same archived data. No fresh search or nonlinear refit was performed. The prior P decision remains failed.

## What was displaced

The table joins each A winner to the recorded start that produced it, then searches P's 160 retained slots for exactly the same serialized input expression including coefficients. The guarded D winner also matches A in these four cases.

| Dataset | Winning A fit | Exact starting expression present in P | Times chosen by P |
|---|---:|---:|---:|
| 31418016 | 2 | 0 | 0 |
| 31418030 | 2 | 20 | 0 |
| 31418032 | 1 | 20 | 0 |
| 31418036 | 2 | 8 | 0 |

Only the first case lost the identical pair from the retained pool. On the other three it survived screening and lost at fit selection. Increasing the eight-pair cutoff alone would leave that problem. Also, 31418032's first A fit won, correcting the earlier statement that the second fit won on all four. See [the input expressions](results/losses.tsv). Exact text matching does not exclude other equivalent inputs.

## A training-only fallback

Keep D's two guarded starts. If its selected expression has training MSE at most 1e-12, return it. Otherwise allow up to two starts from the augmented pool and keep the result with strictly lower training MSE. D wins ties. No split scores, boundary labels, family identity or structure labels enter this rule. The threshold was chosen after seeing these data. It is specific to the response scales of this synthetic comparison.

| Policy | Three-split hits at 1e-24 with valid probes | At 1e-12 | Invalid winners |
|---|---:|---:|---:|
| A, original gradient | 60 | 60 | 4 |
| D, guarded | 62 | 62 | 0 |
| P, product wrappers | 65 | 66 | 0 |
| R, random wrappers | 63 | 63 | 0 |
| D then conditional P | 69 | 70 | 0 |
| D then conditional R | 64 | 64 | 0 |

These are retrospective selections from stored winners. None of the 72 selected expressions in either conditional policy is an exact identity. Each has a recorded counterexample. Both conditional arms trigger on the same 10 cases. P replaces D on nine and adds seven strict hits. The second P fit wins on two of those seven, 31418022 and 31418029. This is the reason to test up to two reserve fits. The product policy beats the random policy by five wins, zero losses and 67 ties, descriptive two-sided exact p = 0.0625. This comparison cannot support a confirmation claim.

The proposal spends more work on difficult cases. P adds 740 recorded loss attempts and R adds 1,059. Adding the measured separate P screen and fit to the charged D cost only on those ten cases would increase total CPU from 164.65 to 184.53 seconds. Dataset 31418012 would cost 7.432 seconds, over the earlier six-second limit. R would also exceed the limit there. These are sums of past measurements, not timings of the shared implementation. See [paired decisions and costs](results/decisions.tsv) and [summary](results/summary.json).

## Shared implementation

The staged screen appends supplements after ordinary exact deduplication and tags which terms were already present. A term supplied by both sources stays in the original pool. The comparator orders terms by their individual scores, size and exact key. Restricting that order to original terms preserves their relative order. The projection between two original terms uses only their columns and the response. A single projection pass can therefore maintain both top-eight lists using the original rounding and tie order. The screen materializes and scores each distinct retained index pair once per generation.

The screen always evaluates the extra terms. Only the extra nonlinear fits are conditional. It uses two bounded ranking arrays instead of storing every pair. Feature storage, the existing cache and the map of up to 16 selected pair results are separate. End-to-end Jetson CPU and memory remain unmeasured.

Local qualification used GCC 14.2 with strict optimized FP. Six Python tests passed, including the archive and schedule checks. A native test compared both rankings against sorted references on 1,000 fixtures and checked the pair limit. The compiled family dispatch accepted 120 scheduled IDs and rejected six controls. This check creates no datasets.

Four existing traces (31417018, 31418012, 31418016, 31418032) were screened with the old and shared implementations on the same machine. All 16 compared slot files were byte-identical across 2,560 row comparisons, counting the original view in each variant. Against the published Jetson rows all 2,560 term-pair and status fields agreed, while 55 rows differed in numerical fields or materialized coefficient text. Cross-machine bit equality is unverified. Require same-toolchain parity on the Jetson before measuring new cases.

[Reproduction commands](REPRODUCE.md) · [Proposed Jetson comparison](JETSON_TASK.md)
