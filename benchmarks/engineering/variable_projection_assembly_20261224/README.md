# Variable projection for nonlinear feature assembly: Jetson screen

This is a bounded offline refit of existing evidence. It does not create data, run evolution, modify production behavior, or claim a statistically general result. The branch preserves the pair-ranking audit input and the original archived records. Raw inputs, source references, outputs, and checksums are under this directory.

## Finding in brief

The prior assembly report's tight-threshold interpretation is corrected. Recounting its selected `FINAL` rows using a **joint** condition (`training MSE <= threshold` and `interpolation MSE <= threshold`) gives, out of four trajectories: baseline B `0, 0, 0, 0`; guided `2, 1, 0, 0`; random partner `2, 1, 0, 0`, for thresholds `1e-4, 1e-6, 1e-8, 1e-12`. Thus neither prior feature-pair selection arm had a joint `1e-8` or `1e-12` recovery. The archived results are unmodified; the independent recount is in `thresholds.py` and its edge cases are unit-tested.

On the four frozen selected pairs, full variable projection (D) reached joint training/interpolation `1e-8` on three trajectories. It did so with roughly 24 times C's aggregate process CPU. When D's recorded best-so-far trace is truncated to C's per-batch CPU, the three new tight-threshold recoveries disappear. The result is a useful coefficient-fitting feasibility signal, but it does not pass the task's gate for fresh confirmation because the benefit does not persist at matched CPU.

## Independent reproduction and qualification

The pair audit ran on Jetson `aarch64`, GCC 13.3.0, Python 3.12, NumPy 1.26.4, with OpenBLAS limited to one thread. The published audit summary reproduced byte-for-byte, including all 80 batch identities and 640 full-pool trial associations. There is one TSV expression-text difference: row 333 (seed `2026128101`, generation 2, rank 4) has the same training MSE and differs in the last binary64 step of a tiny coefficient. The frozen pair for this batch is rank 1, so it is unaffected. The likely platform mechanism is the recorded compiler/platform difference in extended precision: this Jetson's `long double` is 16 bytes with 113 significand bits, versus the 64-bit significand of x86-64 extended precision. Do not treat a matching score as proof that all text or numerical paths are bitwise identical.

The driver's `frozen-pairs.tsv` records one training-best legal pair from each of 80 batches, selected from the eight archived guided trials by public training MSE, then node count, then expression text. A/B/C/D all consume that exact same pair per batch. No pair is re-ranked after refinement. The four independent trajectories are the reporting units; the 80 generations are repeated observations, not 80 independent datasets.

The final strict-FP replay completed all 80 batches in 9.65 process-CPU seconds and 9.69 elapsed seconds, below the authorized 300/600-second numerical cap. Compilation is separate. The full D arm accounts for 9.054 CPU seconds and 9.090 elapsed seconds over the batches; C accounts for 0.374 and 0.375 seconds. The common pair selection and validation costs 0.030 CPU seconds and is reported separately in `run-manifest.txt`. Total driver time also includes final training-selected winner selection and independent interpolation/extrapolation scoring.

## Results

Joint training and interpolation recovery counts (four trajectories):

| Arm | Additional work after frozen pair | 1e-4 | 1e-6 | 1e-8 | 1e-12 | aggregate batch CPU (s) | QR solves | QR work units |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | none | 4 | 3 | 0 | 0 | 0.0037 | 0 | 0 |
| B | coordinate, 4 sweeps / 64 proposal cap / 128 loss cap | 4 | 3 | 0 | 0 | 0.1197 | 0 | 0 |
| C | coordinate, 1024 sweeps / 2048 proposal cap / same 128 loss cap | 4 | 3 | 0 | 0 | 0.3737 | 0 | 0 |
| D | variable projection, up to 128 total trials per batch including initial state | 4 | 3 | 3 | 3 | 9.0544 | 6,504 | 28,163,190 |
| D at C CPU | D best-so-far trace prefix at the same per-batch CPU as C | 4 | 3 | 0 | 0 | 0.3185 | 235 | 995,630 |

D uses the same fixed pair and outer coefficient bounds as other arms. It proposes changes only to constants inside the two term trees, then solves intercept and two term weights with the existing bounded pivoted Householder least-squares routine. At most 128 trials count per batch, including initialization. D made 9,369 inner proposals, accepted 1,155, rejected 8,214, evaluated term rows 1,665,138 times, and passed 814,080 rows through the public score. The total D CPU includes QR; QR is also reported as solver calls and work units. QR's isolated CPU is not separately timed. D's matched trace prefix is an offline replay of measured per-step records, not an additional execution or extra charge.

| Selected trajectory | Arm | Training MSE | Interpolation MSE | Extrapolation MSE | Nodes / depth |
|---|---|---:|---:|---:|---:|
| log/radical, 7101 | A/B/C | 2.2600e-8 | 1.2590e-7 | 3.4914e-7 | 19 / 8 |
|  | D | 6.8169e-17 | 3.4126e-16 | 7.5399e-16 | 15 / 6 |
| log/radical, 7102 | A/B/C | 2.0402e-7 | 2.1847e-7 | 1.0082e-6 | 17 / 7 |
|  | D | 2.9345e-16 | 2.4889e-16 | 1.3790e-15 | 15 / 6 |
| exp/product, 8101 | A/B | 1.1704e-7 | 6.9743e-8 | 6.6122e-7 | 17 / 7 |
|  | C | 1.1674e-7 | 7.0152e-8 | 6.4304e-7 | 17 / 7 |
|  | D | 9.5727e-18 | 6.0726e-18 | 5.3554e-17 | 17 / 7 |
| exp/product, 8102 | A/B/C/D | 7.4577e-6 | 4.3100e-6 | 6.2084e-3 | 13 / 5 |

At the trajectory level, D versus C is 3 wins, 0 losses, 1 tie for each of training, interpolation, and extrapolation MSE. The only tie is the 8102 trajectory. With only four trajectories, this is not meaningful population-level statistical evidence (exact one-sided paired sign/McNemar evidence is not below conventional significance). D at C's matched CPU is the same selected model as A in all four trajectories and has no additional `1e-8` recoveries. Because the cap is measured process CPU, tiny host scheduling/timing variation can change the last eligible D trace counter; the selected model and score are checked exactly in the replay, while those matched-trace counters are not treated as deterministic work counts.

D's three very small-error outcomes correspond to a near-target functional structure in the saved expression text, with fitted inner constants and outer coefficients. However, the interval-counterexample checker reports **disproved** for every returned final expression across all 20 arm/trajectory records; no result is proved equivalent. Numerical recovery here means thresholded approximation only. On 8102, the frozen pair has no inner constant slot and lacks the target exponential-product component, so D has no structural degree of freedom to repair it; it remains a useful counterexample to coefficient-only refinement.

## Interpretation

The pair audit shows that joint ranking repaired a shortlist/anchor bottleneck for log/radical features: both required call shapes were available in the pool and the fixed ranked pairs were excellent starting points. Variable projection then corrected inner constants and linear coefficients on three of four selected trajectories. This isolates a substantial **fitting** opportunity when a suitable pair is already present. It does not demonstrate autonomous structural discovery from arbitrary initial populations, nor does it justify production integration under a matched process-CPU objective.

The fourth trajectory shows the earliest remaining failure in this screen is structural coverage of the frozen pair. For the other three, the bottleneck after pair selection is nonlinear constant refinement; ordinary coordinate refinement made little or no progress under its 128 attempt cap. D's current QR-heavy implementation is too costly: 6,504 solves and 28.16 million solver work units dominate its practical tradeoff. This four-trajectory diagnostic cannot rank general workload-level effects.

Recommendation: do not open a production PR for this operator. The next bounded experiment should first reduce variable-projection cost without changing candidate order or selection (for example, cache the unaffected term prediction column and avoid re-evaluating it for every inner-constant trial), then require a fresh paired dataset study where the gain persists under equal CPU and is independently witness-checked. Keep structural pair generation and fitting claims separate.

## Reproduction

Run from the repository root on the Jetson. The pair-audit source directory and archived inputs are included here. `reproduce.sh` compiles both helpers with strict optimized flags, replays the audit, executes the frozen-pair refit, and runs deterministic record checks. The C++ replay uses the same sampling inputs and no test rows for pair selection or fitting. Compilation is outside the numerical cap.

```sh
bash benchmarks/engineering/variable_projection_assembly_20261224/reproduce.sh
```

Raw batch rows, every variable-projection step, selected-pair records, final held-out scores, reference sidecar and interval witness outcomes are in `results/`. `SOURCE-SHA256SUMS` and `results/RESULTS.SHA256SUMS` cover input and output artifacts.

Representative full-D outputs illustrate the numerical gains while preserving the original expression grammar:

```text
log/radical, seed 2026127101:
((0.38287807732466783 + (0.85090057011835274 * log((x0 + 1.0999984741210938)))) + (0.87608717805969882 * sqrt((x1 + 1.2000007629394531))))

exp/product, seed 2026128101:
(((-4.7949628182906376e-07) + (0.83724378606487249 * exp(((x0 * 0.4001307487487793) * x1)))) + ((-0.3020686532269849) * sin((x2 * (-0.49888706207275391)))))
```

The first two log/radical finalists and the 8101 exponential finalist have the expected broad mathematical structure but are not accepted as exact equations by the witness checker. Their fitted constants are close enough for very small sampled MSE, and the checker finds a real-domain counterexample for each.
