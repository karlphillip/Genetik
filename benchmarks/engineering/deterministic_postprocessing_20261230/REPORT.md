# Deterministic folding of selected scalar expressions

This is an isolated x86-64 engineering comparison on Genetik `8d8663226691bac7a8eb14a7d633790ad85178b2`. It changes no production code. PR #56 proposed a mutation during search. Here all candidate selection is already complete and the original expression remains available.

## Outcome

The two objectives diverge. Preserving exact arithmetic gives a smaller reduction in size and a modest evaluation benefit. Allowing the native evaluator to replace rounded constants and elementary functions gives a larger benefit, with a demonstrated change to some real functions. Keep the original as the mathematical record if using an optimized numerical copy.

| Measure | Original | Exact arithmetic | Checked binary64 |
|---|---:|---:|---:|
| Outputs shortened, out of 510 | 0 | 206 | 402 |
| Total nodes | 11,827 | 11,169 | 9,892 |
| Reduction in nodes | — | 5.56% | 16.36% |
| Median nodes | 24 | 22 | 19 |
| Evaluated arithmetic operations, training plus test | 4,202,368 | 3,979,136 | 3,346,048 |
| Median process CPU per 510 × 512-row batch | 76.37 ms | 71.90 ms | 63.94 ms |
| Median paired batch speedup | 1 | 1.063× | 1.173× |
| Range over nine paired rounds | — | 0.980–1.173× | 1.043–1.280× |

The exact pass fell short of the plan's 10% compression signal. The checked binary64 pass exceeded both performance signals and passed all sampled binary64 checks. Each timing includes native MSE evaluation and its ordinary workspace. Fold planning, input parsing, archive I/O, and output verification are outside the batch timings. No fit or search ran. These results cannot establish improvements to discovery, training time or end-to-end search.

## Arithmetic and meaning

The prototype uses the existing checked operations without reassociation. It visits the postfix tree once. Bounds apply to newly materialized literals, so a valid intermediate outside the literal range can contribute to a legal parent. Variable-dependent operators stay intact. The optional interval allows callers to restrict new literals further. Nonfinite and invalid results are never materialized. Each remaining operator keeps its original source index for invalid-result diagnostics. Counts of executed operations and compacted node positions can change.

* **Exact arithmetic** accepts a constant-only region only when each +, −, × or ÷ is exact on its given binary64 inputs. Addition and subtraction use the FastTwoSum residual test. Products and inverse products compare normalized integer significands and exponents. A separate Python rational traversal verified all 267 maximal replacements as exact over the original binary64 literals. This preserves a represented equation within this scope. It says nothing about whether the original equation was the generating law.
* **Checked binary64** also admits rounded arithmetic and the panel's sin, cos, exp, log and square root. Of the 766 maximal replacements, 211 were equal under the rational check, 57 differed in exact rational value across 51 records, and 498 were left unclassified by that check. A local difference alone need not change the whole equation.

### Supplementary whole-equation witnesses

After the timed comparison, the audit checked all 70 original expressions without elementary calls at up to five fixed rational input vectors. Component i at offset j is (1 + ((i + j) mod 5))/8. All coordinates lie inside the respective boxes. Rational evaluation treated each parsed binary64 literal as its exact rational value. An unequal pair at any defined point disproves equality over the reals. Agreement at sampled points cannot establish equality.

Five checked-binary64 records, corresponding to four distinct original expressions, differed at offset zero. All had two inputs, so the witness point was (1/8, 1/4).

| Family | Dataset | Arm | Change, optimized minus original, approximately |
|---|---:|---|---:|
| Mixed | 142000006 | C | +1.81e-18 |
| Mixed | 142000025 | C | +2.34e-18 |
| Mixed | 142000039 | C | −1.98e-20 |
| Log/radical | 142040025 | A and B | +4.40e-17 each |

The rows describe fitted expressions and may lack operations used by their target family. For example, in the first case, replacing the real arithmetic of `1.8125 - ((-0.25) / 1.4052793664897685)` with the single rounded literal `1.990400569780991` changes the real value. Exact fractions are in [the supplemental records](results/summary.json). The exact-arithmetic version retained that division and subtraction. No label about the target's true identity was used.

## Coverage and checks

The [local plan](PLAN.md) was recorded before running this comparison. The input archive is the PR #140 V2 public-API output panel. We kept A and B, replaced all original C entries with their corrected C replays, and checked dataset, search, initializer and workload keys. This gives 510 records on 170 synthetic datasets, containing 288 distinct original expression strings. These are repeated operational workloads, not independent samples. We excluded the 176 outputs used in the earlier PR review from the comparison. No test value participates in rewriting.

| Family | Records | Shortened, exact | Shortened, binary64 | Total node reduction, exact / binary64 |
|---|---:|---:|---:|---:|
| Mixed interaction | 120 | 48 | 94 | 4.6% / 15.3% |
| Log/radical | 90 | 31 | 74 | 4.6% / 19.9% |
| Nested | 60 | 19 | 42 | 3.1% / 12.9% |
| Polynomial | 60 | 34 | 51 | 7.9% / 14.1% |
| Transcendental | 60 | 26 | 47 | 6.8% / 17.7% |
| Fitted compound | 60 | 24 | 52 | 5.0% / 18.3% |
| Nonlinear product | 30 | 9 | 18 | 7.1% / 16.1% |
| Feynman-shaped | 30 | 15 | 24 | 10.5% / 18.2% |

Each variant matched all 337,920 training and test prediction bit patterns, all stored MSE values, 43,662 valid stress prediction bit patterns and 1,938 invalid stress results including first failing original node. Stress points include endpoints and both signs of zero, including zeros outside the log/radical training domain. Repeat runs, idempotence, grammar, size and depth limits, ownership and serialization checks passed. Data-dependent invalid points remain invalid.

Release and ASan/UBSan contracts passed. The full ASan/UBSan replay matched the Release TSV byte for byte. LeakSanitizer reported that ptrace prevented operation on its first attempt. The successful run disabled leak detection, so leak checking is unqualified. The separate rational oracle agreed on 44,876 finite scalar arithmetic tests including cancellation, subnormal and rounding cases. The input loader initially rejected the archive's literal dash success marker before execution. It now requires that marker. Python formatting and lint issues were resolved and results reproduced.

## Timing scope and limits

GCC 14.2.0, x86-64, Python 3.12.16, C++20 with -O3 -DNDEBUG -fno-fast-math -ffp-contract=off, serial, same-host. The implementation uses Genetik internals, keeps the expression limits, accepts only the panel's nine operators and up to 63 source nodes, and refuses custom callbacks before evaluation. It assumes round-to-nearest, gradual underflow, non-trapping arithmetic, and the same math environment for rewriting and evaluation. Floating-point environment flags and errno are outside the comparison. No cross-host equivalence, continuous-domain safety, hard memory ceiling or ARM64 speedup is asserted.

Each timed round used eight scans of the batch and 32 scans for one-time folding in cyclic or alternating order. Warmups are recorded as round −1 and excluded. Median paired ratios need not equal ratios of medians. One-time cost was roughly 0.74 μs per record for either pass. The process clock was coarse at this scale, with zero-duration warmup samples. Dividing the median panel fold cost by the median paired savings per row suggests roughly 42 rows for exact and 17 for binary64. These are rough aggregate amortization estimates. Unchanged expressions cannot amortize a pass through fewer operations. The timing ranges reflect this machine and run, not confidence intervals.

See [reproduction steps](REPRODUCE.md), [per-record expressions and counters](results/outputs.tsv), [raw timing rounds](results/times.tsv) and [audit](results/summary.json).
