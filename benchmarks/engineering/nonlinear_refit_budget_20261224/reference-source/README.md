# Nonlinear assembly under a refinement budget

This is a retrospective engineering probe on the [four published trajectories](https://github.com/karlphillip/Genetik/tree/8d87eda0c5a0c77c2ee8347f843b9702f11a2001/benchmarks/engineering/variable_projection_assembly_20261224). All hypotheses here were informed by earlier results, including the fourth failure. The archive has 80 batches, 640 legal pair candidates and 9,449 D trial snapshots. Each trajectory reuses one training dataset for all 20 batches. There are four data points for comparing outcomes. No evolution, fresh sampling, production change or competitive ranking.

## Scheduling the original variable projection

The Jetson report's matched per-batch comparison stands. I checked the final and truncated best states for every D trace and rescored all 20 archived selections. The trace prefix at each batch's coordinate CPU budget gave zero joint training and interpolation hits at 1e-8.

What if refitting waits until the end? Choose the trajectory's best unrefined A expression by training MSE, then node count and text. Give just its D trace the sum of C's 20 batch CPU times on that trajectory. Use the last completed trial at or below that cap. Only then rescore on the original splits.

| Seed suffix | Generation | Cap (ms) | Trial | Training MSE | Interpolation MSE | Extrapolation MSE |
|---|---:|---:|---:|---:|---:|---:|
| 7101 | 17 | 91.041 | 70 | 6.25e-12 | 4.45e-11 | 1.00e-10 |
| 7102 | 14 | 90.185 | 74 | 2.14e-10 | 1.52e-10 | 9.21e-10 |
| 8101 | 20 | 100.790 | 89 | 4.25e-14 | 2.81e-14 | 2.44e-13 |
| 8102 | 20 | 91.720 | 1 | 7.46e-6 | 4.31e-6 | 6.21e-3 |

This recovers the full D count at 1e-8, but only one of the three at 1e-12. These are counterfactual trace prefixes with already known C budgets. A real deadline needs allowance for deciding when to stop, scoring, and any in-flight trial. No timing credit for omitted work is transferable to a live search. The prior 24-fold D/C aggregate cost is for refining all batches. Its timing did not isolate QR.

## Test the existing fitter before optimizing QR

[probe.cpp](probe.cpp) uses the current public fitConstants and fitSelectedConstants APIs. All native arms share the same 640 materialized archived trials. Each is decoded, its affine shell and terms checked, and rescored on the same 128 training rows. Sort by public training MSE, node count, canonical text, generation and rank. Start with the best unmodified expression as incumbent. Tracker updates use training loss, nodes and text only. Freeze all selections before scoring 256 interpolation and 256 wider-range rows per trajectory. The wider range overlaps training.

* C uses the archived extended coordinate settings. LM uses ordinary Levenberg–Marquardt with its shipped defaults. Both use [-2, 2] bounds and at most 128 loss attempts per fit. Starting loss and final public rescore are checked. The arm timer includes the extra verification pass. The fitter's loss counter excludes it.
* 20 fits one winner per batch. 1 uses the best overall. 2 uses the first two raw trial entries, which may be redundant. The div variants keep the first entry and then the first with a different unordered pair of unary root operators, if present. All two-fit arms can access the same 160 already scored trials per trajectory.
* Scale variants insert an argument multiplier initialized to 1 in each term with no literal. If the combined expression violates 31 nodes or depth eight, use the original. This changes the available model class after optimization. It does not change initial loss on the archived rows.
* S fits the intercept, two outer weights and at most the first postfix literal within each term. Further literals stay fixed. This is a fixed parameter choice with no retries. Ordinary LM1 immediately hit a singular system on both log/radical winners. For instance, two additive shifts inside a single logarithm have identical derivative columns. Changing only one preserves an adjustable shift. The heuristic can freeze important coefficients on other problems.

| Refitting policy | Total fits | Loss attempts | Joint ≤1e-12 | Median total refinement CPU (ms) |
|---|---:|---:|---:|---:|
| C20 | 80 | 10,240 | 0/4 | 232.0 |
| LM20 | 80 | 1,675 | 3/4 | 207.8 |
| LM1 | 4 | 22 | 1/4 | 4.0 |
| S1 | 4 | 60 | 3/4 | 11.4 |
| S2scale | 8 | 370 | 3/4 | 48.0 |
| Sdiv | 8 | 172 | 3/4 | 24.0 |
| LMdivScale | 8 | 178 | 2/4 | 20.0 |
| CdivScale | 8 | 1,024 | 0/4 | 28.0 |
| SdivScale | 8 | 287 | 4/4 | 40.0 |

The fourth winner originally used two sine terms. In generations 13 and 20, ranks 6–8 already paired a sine with an exponential of the product. The exponential argument had no literal for frequency or scale. SdivScale selected generation 20 rank 6 after fitting the added multiplier to about 0.40678938. The best two raw entries with scales and the diverse entries without scales both missed the fourth threshold. The results only establish what happened on these known candidates.

**All 56 output records were disproved by interval witnesses**, including the four SdivScale approximations. The strongest claim here is numerical, with worst interpolation MSE 1.55e-20 and worst wider-range MSE 1.34e-17 for SdivScale. There are repeated expressions across policies. Do not count these outputs as distinct equations.

## Scope of timing

The native table uses x86-64 Linux, GCC 14.2, strict -O3, Python 3.12.16 and serial execution. The median is taken over 13 rotations of the 13 policies, summing all four trajectory times in each rotation. All non-timing outputs agreed. C20 used 220–252 ms and SdivScale used 32–52.3 ms across rotations. CPU counters here are coarse, sometimes returning zero for a short individual fit. Refer to the wall times as a cross-check. The refinement timers include the policy scan, modifications, fits, verification and winner updates. They exclude shared input preparation, sort, feature generation, pairing, search and held-out evaluation. All policies use a common sorted archive, which could cost more than an online baseline. These figures cannot estimate end-to-end speedup or Jetson latency. LM derivative and linear algebra work differs from coordinate work. See the [complete results](results/summary.txt), [fit records](results/refits.tsv), [rotations](results/timing.tsv), [prefixes](results/pooled.tsv) and [witnesses](results/witnesses.jsonl).

## Replay

From this branch's repository root with Git, Bash, GCC and Python 3 on Linux, run

```sh
git fetch origin investigation/variable-projection-assembly-20261224
bash benchmarks/engineering/nonlinear_refit_budget_20261224/replay.sh
```

The script exports Genetik headers and the interval checker at 28e9be6b5f930e6ea876e6fa4800df934cc769fb and reads the archived replay driver, original pair trials and Jetson records at 8d87eda0c5a0c77c2ee8347f843b9702f11a2001. It checks input SHA-256, compiles against those headers, then runs the bounded audit in a new directory. There is a 120-second elapsed limit on the audit with 10 CPU seconds per process, excluding compilation. The original C winners and all 80 batch choices must replay. Differences in compiler and math library may affect tie breaking. Investigate discrepancies before comparing.

The local check used connector-exported files and the same compile and audit commands, with all 18 local headers verified against main. The Git export wrapper was syntax checked. See the [next Jetson task](JETSON_TASK.md) for a proposed independent check.

A second full replay with the batch-index assertion enabled matched all stored non-timing outputs. A local ASan/UBSan build at -O1 also matched the Release non-timing records with leak detection disabled. LeakSanitizer failed at shutdown under the local tracing environment, so leak detection remains unverified.
