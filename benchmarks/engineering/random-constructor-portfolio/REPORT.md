# Complementary symbolic-regression strategies

## Decision

The six-node, two-slot constructive initializer is a viable opt-in feature. It clears the frozen mixed-interaction criterion and repairs the log/radical regression of the earlier reduced initializer. The 75/25 heterogeneous portfolio also improves mixed recovery, but it regresses log/radical recovery and is rejected. The ordinary two-search control does not explain the portfolio gain. Keep the public default unchanged and expose only the successful minimal correction as an optional `InitialExpressionProvider`.

One additional nonlinear equation (`exp(-0.4*x)*cos(z)+0.1*x`) has an unfavorable but statistically inconclusive result (2/40 versus 6/40); this is a caveat, not evidence to tune on. A separate nonlinear product equation improves (26/40 versus 11/40). Both outcomes are retained.

## Prior result audit

The prior raw evidence was independently recomputed with the audit scripts and raw archive preserved in the earlier initializer worktree at commit `a3937b4c`; copies and audit output remain in the local investigation worktree. The archived constructor’s original independently sampled mixed-interaction result was 29/40 versus 2/40 baseline (constructor-only recovery 28/40, one more during evolution); the separate old log/radical result was 0/20 versus 5/20. These are exploratory historical results selected from a 17x CPU comparison, not this report’s fresh confirmation. The archive sums to 105.9 process-CPU minutes against the 240 CPU-minute authorization; the CPU-capped subset used 92.1 minutes, had 18.7 minutes unused and 58.2 seconds aggregate overshoot.

## Fresh confirmation design

Settings and thresholds are frozen in `PLAN.md`. Runs use public `symbolicRegression()`, strict optimized builds (`-O3 -DNDEBUG -fno-fast-math -ffp-contract=off`), GCC 13.3 on AArch64 Jetson, deterministic paired search seeds and independently generated training/test inputs. Model choice uses training MSE, then node count, then expression text; test data is reporting-only. A recovery is numerical: both training and held-out MSE are at most `1e-4`.

The 17x primary comparison has 20 independently sampled datasets and two paired search seeds per dataset for each of mixed interaction (workload 4), nested composition (5), and log/radical (8). Dataset-cluster bootstrap intervals keep the two searches together; exact paired sign-flip p-values use dataset means. Configuration A is ordinary search, B is the previous five-node/eight-slot initializer, C is the six-node/two-slot correction, D is a 75/25 conventional/constructive portfolio, and CTRL is the matched two-conventional-search split.

### Primary outcomes (40 searches per workload)

| Workload | A baseline | B old | C corrected | D portfolio | CTRL | C vs A paired W/L/T | C cluster gain (95% interval), raw p, Holm p |
|---|---:|---:|---:|---:|---:|---:|---|
| Mixed interaction | 1/40 | 30/40 | 23/40 | 29/40 | 2/40 | 22/0/18 | +0.55 [0.375, 0.700], 0.000061, 0.000183 |
| Nested composition | 1/40 | 2/40 | 0/40 | 0/40 | 0/40 | 0/1/39 | -0.025 [-0.075, 0], 1, 1 |
| Log/radical | 4/40 | 2/40 | 18/40 | 1/40 | 1/40 | 17/3/20 | +0.35 [0.175, 0.525], 0.00500, 0.01001 |

The table's raw exact sign-flip p-values use dataset-cluster mean recovery differences. Holm step-down correction across the three preregistered primary C-versus-A workload comparisons gives adjusted p-values 0.000183, 1, and 0.01001. The exploratory B/D/CTRL contrasts below are unadjusted and are not part of this primary family.

C retains `(23-1)/(30-1) = 75.9%` of B’s incremental mixed recovery, narrowly above the frozen 75% threshold. For mixed interaction, B vs A was 29/0/11 paired W/L/T, cluster gain +0.725 [0.600, 0.850], p=3.8e-6. D vs A was 28/0/12, +0.700 [0.525, 0.850], p=1.5e-5; D vs CTRL was 27/0/13, +0.675 [0.525, 0.825], p=1.5e-5. Despite that mixed benefit, D’s 1/40 log/radical recovery versus A’s 4/40 is an unacceptable portfolio tradeoff under the frozen guardrail.

C’s median process CPU seconds on mixed/nested/log-radical were 4.093/4.641/3.346 versus A’s 4.117/4.665/3.353. The constructor itself used median CPU 0.880/0.876/0.354 seconds on those workloads. Across the three primary workloads C achieved 41 recoveries in 483.6 CPU seconds (0.0848 recoveries/CPU-second); A achieved 6 in 485.7 seconds (0.0124). C’s median final node counts were 21/20/21.5 versus A’s 24.5/25/24. C log/radical test-MSE median was 0.0001774 versus 0.0065133 for A. C nested test-MSE median was 0.003872 versus 0.006714; neither had meaningful numerical recovery there.

### Stage diagnosis and complementarity

On the mixed confirmation searches, B already had 29/40 test-visible threshold hits in its initial batch and reached 30/40 after evolution; final refinement added none. C had 22/40 initial hits and 23/40 after evolution. On log/radical B had no initial hit, one after evolution and two after final refinement; C had no initial hit, nine after evolution and 18 after refinement. Thus the corrected initializer’s log/radical gain was evolutionary/refinement discovery enabled by six-node feature availability, rather than a constructed expression directly solving the workload.

This retrospective analysis uses the fresh A/B records in `confirm-17x-primary.tsv`, after both complete searches had run. The paired recovery matrix is mixed: both 1, baseline-only 0, constructor-only 29, neither 10; nested: both 0, baseline-only 1, constructor-only 2, neither 37; log/radical: both 0, baseline-only 4, constructor-only 2, neither 34. The retrospective union is therefore 30/40, 3/40, and 6/40. Training-only model ordering retained the successful returned expression in every pair where either strategy recovered. These unions are diagnostic upper bounds from two fully funded searches; they are not results achievable by one ordinary-budget run and are separate from the operational C/portfolio outcomes above.

### Minimal correction ablation

A post-hoc factorial ablation on the same mixed/log dataset and seed pairs isolates feature ceiling and slots:

| Workload | 5 nodes / 8 slots (B) | 5 nodes / 2 slots (B2) | 6 nodes / 2 slots (C) | 6 nodes / 8 slots (C8) |
|---|---:|---:|---:|---:|
| Mixed | 30/40 | 29/40 | 23/40 | 25/40 |
| Log/radical | 2/40 | 0/40 | 18/40 | 16/40 |

C8 vs C on mixed was 2 wins/0 losses/38 ties; on log/radical it was 4/6/30. The decisive factor is the six-node feature ceiling. Two rather than eight constructed slots did not materially reduce mixed recovery and preserves six conventional initialization opportunities. This ablation was diagnostic, not used to retune confirmation.

### Other workloads and generalization

A fresh 20-dataset × 2-seed A/C guardrail matrix gives: linear 40/40 vs 40/40; polynomial 40/40 vs 40/40; compound 40/40 vs 40/40; transcendental 37/40 vs 40/40; rational workload 6: 0/40 vs 0/40; added equation 7 `exp(-0.4*x)*cos(z)+0.1*x`: 6/40 vs 2/40; added nonlinear product 9 `sin(0.7*x)*exp(0.2*z)+0.15`: 11/40 vs 26/40; added rational 10: 1/40 vs 0/40. For equation 7 the paired result was 2 wins/6 losses/32 ties, cluster change -0.10 [−0.25, 0.05], p=0.359. Its median held-out MSE was 0.000784 versus 0.000237 baseline, while node count was lower (21 vs 23). For equation 9 the paired result was 16/1/23, +0.375 [0.20, 0.55], p=0.00146; median test MSE was 3.64e-5 versus 5.73e-4. Rational equation 10 lost one recovery but had a lower median test MSE (0.000274 vs 0.002297). Baseline-complete polynomial/compound performance was retained; C reduced median node counts on polynomial (15 vs 21) and compound (17 vs 26).

The additional-equation outcomes are mixed. They show generalization to a nonlinear product but do not establish universal benefit. The equation-7 point regression is preserved explicitly; its clustered interval includes no difference. No post-confirmation tuning was performed.

### Budget sensitivity

At 5x, on the same 20 primary datasets with one paired search seed per dataset, C recovered mixed 12/20 versus A 1/20, nested 1/20 versus 0/20, and log/radical 3/20 versus 1/20. C median CPU was 1.257/1.397/1.019 seconds versus A 1.261/1.427/1.028. At 1x, construction was infeasible under the calibrated caps (roughly 0.23–0.33 CPU seconds versus 0.35–0.88 seconds to initialize); those attempts are retained as cap overruns and not portrayed as equal-budget wins. Linear recovery remained 20/20 for both A/C, although C’s absolute CPU was about 0.074 sec versus 0.013 sec due to unnecessary construction overhead. This initializer should therefore be explicitly opt-in and not used for easy workloads where baseline already solves immediately.

## Implementation and validation

The opt-in provider is isolated in `genetik/ConstructiveInitializer.hpp`, uses a local deterministic RNG, bounded work/memory/pair limits, the existing grammar/evaluator/initial-expression-provider API, and returns ordinary checked `Expression`s. Search defaults and the generic GA are unchanged. The production integration uses six feature nodes and two initializer slots; callers can retain ordinary random initialization for all other positions. The provider has no shared mutable state and repeated concurrent calls are deterministic. Across the matrix, the child-process peak RSS high-water mark was 49,864 KiB; this includes runtime and search memory, so it is not an isolated initializer-only peak. The configured 64 MiB ceiling bounds the provider’s estimated feature workspace rather than total process RSS.

`tests/constructive_initializer.cpp` verifies deterministic output, concurrent reentrancy, valid expression bounds/evaluation, work exhaustion, invalid configuration, unsupported grammar, and public `symbolicRegression()` integration. The standalone example compiles and runs. A differential executable compares the extracted provider with the exact preserved implementation over 12 batches (three workload grammars × four seeds); status, work units, expression count and ordered expression strings matched exactly. Strict optimized benchmark compilation and every raw per-seed result are preserved under `results/`.

## Reproduction

```sh
g++ -std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -I. -Igenetik \
  benchmarks/engineering/random-constructor-portfolio/source/restart_experiment.cpp \
  -o build/engineering/portfolio-exp

python3 benchmarks/engineering/random-constructor-portfolio/portfolio.py \
  --exe build/engineering/portfolio-exp \
  --out /tmp/primary.tsv --workloads 4,5,8 --first-data-seed 93001 \
  --datasets 20 --first-search-seed 95001 --seeds-per-dataset 2 \
  --budget 17 --configs A,B,C,D,CTRL --slots 2

python3 benchmarks/engineering/random-constructor-portfolio/analyze.py \
  /tmp/primary.tsv --compare A
```

The fresh broader A/C matrix is reproduced by changing workloads to `0,1,2,3,6,7,9,10`, data seed to `96001`, search seed to `97001`, and configs to `A,C`. The exact archived TSVs are the authoritative per-seed measurements. The prior experiment remains preserved at `a3937b4c` and `ce3cd3e7491181993f570617b6cc0be21d4af4a6`; its results are historical context, separate from fresh confirmation.
