# PR #93 rational-initializer held-out benchmark

## Frozen design

The study started from freshly fetched `origin/main` at `819977365d3144e45dfba835247efb87f8e88d73`. It built the baseline at `ef0fe80e51330104c2ddcf710e66340f152bd2fa` and the candidate at `819977365d3144e45dfba835247efb87f8e88d73`. The bounded target protocol SHA-256 is `8a2cf6a7a07aab7bab017640254fcae5cc8f8c6431426d33350fa0b4d6c1979b`. All target outputs were frozen before either held-out assessment was run.

The same public `symbolicRegression` entry point, `rationalInitialExpressionProvider`, one reserved slot, grammar, initializer budget, and search budgets were used in both arms. The initializer had a 300-unit ceiling; the rational fitter was capped at numerator and denominator degree 1, five parameters, and coefficient magnitude 8. Search allowed 24 candidates initially, 120 candidate evaluations, 3,000 training-loss attempts, and 20 generation attempts. Each expression used ordinary LM with bounds [-8,8], 64 iterations, 64 objective evaluations, 64 Jacobians, and 1,000,000 mathematical operations. All invocations were limited to one CPU with 30 CPU seconds and 60 wall seconds plus the same supervisor allowance.

The tasks were generated without noise from:

- **A:** `(0.7 - 0.3*x + 0.2*x^2) / (1.4 + 0.25*x + 0.15*x^2)`, with a nonconstant denominator bounded below by approximately 1.2958 on [-1,1].
- **B:** `(0.45 + 0.35*x) / (1.35 + 0.2*x^2) + 0.55*sin(1.6*x)`, whose denominator is at least 1.35 on [-1,1].

Each task used the same 31-point training grid `x_i=-1+2*i/30` and disjoint 32-point held-out grid `x_j=-1+2*(j+0.5)/32`. The CSV hashes and deterministic `.17g` generation rule are in `plan/frozen-study-plan.json`. Each task used four new paired seeds; arm order alternated within each seed pair.

Held-out normalized RMSE is **held-out RMSE divided by max(1, training-target RMS)**. Recovery is normalized RMSE <= 1e-6. No model was refit after selection. The initializer CPU column is measured around the provider using `std::clock`; zero values are below that timer's observed granularity, while the bounded process-tree CPU/wall and charged totals include the complete invocation.

## Synthetic qualification

Before target protocol freeze, the actual baseline and candidate binaries and independent scorer ran in the bounded qualification package on different synthetic data. Both fitters stopped with `resource_limit` after a completed model and identical 248 initializer work units. Baseline offered no expression; candidate offered and admitted the model. The scorer matched all 31 public training predictions exactly for both exports and independently produced finite held-out scores. The qualification package and ledger are preserved under `rehearsal/qualification-v2/`.

## Results

All 16 target processes completed, returned an equation, consumed all 120 candidate evaluations, and stopped at `evaluation_budget`; no target was missing or timed out. The fitter returned `resource_limit` with 248 initializer work units in every run. Baseline offered no expression in 0/8 runs. Candidate offered and admitted the completed model in 8/8 runs. Each candidate initializer was a task-specific training-mean constant divided by 1: `(0.54747606433061957 / 1.0)` for A and `(0.3172706820269926 / 1.0)` for B. After the winners were frozen, independent scoring showed that all eight candidate winners improved on their initializer on held-out data (as well as on training MSE). The scorecard shows initializer → winner held-out normalized RMSE per candidate run. The baseline interface exposes no initializer expression on its empty batch, so its selected internal fitter model cannot be identified without a duplicate fit; no extra fit was performed.

| Task | Mean baseline winner normalized RMSE | Mean candidate initializer normalized RMSE | Mean candidate winner normalized RMSE | Candidate better / tie / worse | Baseline recoveries | Candidate recoveries |
|---|---:|---:|---:|---:|---:|---:|
| A | 0.098618183 | 0.17666521 | 0.060905695 | 2 / 1 / 1 | 0/4 | 0/4 |
| B | 0.064360325 | 0.52989023 | 0.041869682 | 3 / 0 / 1 | 0/4 | 0/4 |

Paired outcomes are computed from normalized held-out RMSE, with an absolute difference <= 1e-12 counted as a tie. Every pair was complete. For task A / seed 202612031, candidate minus baseline normalized held-out RMSE is `0.0000000000011013898126854826` (approximately `1.1014e-12`), just above the frozen tie tolerance; this pair remains a candidate loss. No final winner or captured initializer met the 1e-6 recovery threshold (0/16 winners; 0/8 initializers). Exact symbolic equivalence was not separately decided; numerical misses are not labeled as structural recovery. The complete equations and metrics appear in `SCORECARD.md` and `scorecard.csv`.

### Cost totals by task and arm

| Task | Arm | Initializer CPU s | Search CPU s | Adapter CPU s | Bounded worker-tree CPU s | Charged CPU s | Bounded target wall s | Charged wall s | Candidate evaluations | Training-loss attempts |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | baseline | 0 | 0.572787 | 0.572787 | 1.60111 | 12.9209 | 1.2344 | 13.2344 | 480 | 3400 |
| A | candidate | 0.006917 | 0.653345 | 0.660262 | 1.64521 | 13.0025 | 1.29078 | 13.2908 | 480 | 3273 |
| B | baseline | 0 | 0.606226 | 0.606226 | 1.61131 | 12.9591 | 1.25772 | 13.2577 | 480 | 2934 |
| B | candidate | 0.003592 | 0.667201 | 0.670793 | 1.66028 | 13.016 | 1.30933 | 13.3093 | 480 | 3008 |

### Domain checks and interpretation

All 16 returned trees are valid over the closed interval under the retrospective original-divisor check. The original frozen scorer marked task B / seed 202612042 candidate `uncertain` because its interval routine bounded `sin(2.3985282804055719)` as [-1,1]. The additive offline check preserves the source-level divisor and proves that denominator nonzero: the literal is a nonzero exact binary64 rational, so it cannot be a nonzero integer multiple of irrational pi; the computed divisor is approximately 0.6765476854. The other divisor in that expression is the nonzero literal -7.9999452627609156. The original scorer output remains unchanged; the additive correction is in `results/retrospective-domain-assessment-v2.json` with source `retrospective_domain_check.py`.

The candidate won five of eight held-out error pairs (A: 2 better, 1 tie, 1 worse; B: 3 better, 0 ties, 1 worse). Mean normalized error was lower for candidate in both tasks, but neither arm recovered either target numerically, and no captured initializer met the recovery threshold. Exact symbolic equivalence was not separately decided. This is evidence that the initializer affected search usefully at this budget, not evidence of rational-family recovery. Keep PR #93's behavior in the opt-in initializer and evaluate another family before drawing a general performance conclusion; production defaults remain unchanged.

Bounded execution verified all 21 invocations in the target protocol. The target-program ledger charged 67.372606 CPU seconds and 68.908534 wall seconds, including supervisor allowances. The separate synthetic qualification ledger is preserved under `results/ledgers/qualification/`. The complete target ledger, frozen winners, score outputs, and checksums are retained with this package.
