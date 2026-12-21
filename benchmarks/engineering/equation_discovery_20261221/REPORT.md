# Focused Genetik equation-discovery benchmark

**Status:** local engineering benchmark on branch `investigation/equation-discovery-benchmark-20261221`, based on `origin/main` at `a4bd5cf61455fe64ea7faef12dce0d8e033026c5`. No production algorithm or historical evidence was changed.

## Findings

The archived PR #140 recount confirms that all six extra `1e-12` joint training/interpolation recoveries for C were already present in its recorded generation-zero best: one mixed-interaction and five log/radical cases. This establishes that those wins did not first appear in a later published generation or final refinement. The archive did not retain the complete raw initial population or constructor outputs, so it cannot distinguish a raw constructed candidate from an ordinary random candidate followed by initial fitting. The six cases are numerical recoveries; they are not proved symbolic recoveries.

In this fresh, deliberately small development matrix, the constructor returns two candidates on every linear, rational, and trigonometric 2-variable run. It returns `resource_limit` on all 3-variable polynomial, nested, and exponential-product runs, all 5-variable Feynman-shaped runs, and all log/radical runs. Successful construction costs about 1.33–1.35 process-CPU seconds; the log/radical fallback costs about 0.79–0.80 seconds. The constructor-only arm D gives strong results on the simple linear and rational cases but spends only about 1.36 seconds of a nominal 3- or 10-second allowance. It is not a full-budget replacement for evolution.

The 10-second numerical recovery counts at `1e-4` are A/B/C/D: linear 1/1/2/2; rational 2/2/2/2; trig interaction 2/2/2/2; log/radical 1/1/1/0; exponential product 2/2/2/0; Feynman-shaped 1/1/1/0; polynomial 0/0/0/0; nested composition 0/0/0/0 (each cell is out of 2 dataset seeds). At 3 seconds they are linear 1/1/2/2; rational 1/1/2/2; trig 2/2/2/2; exponential product 0/1/1/0; Feynman-shaped 1/1/1/0; and zero for log/radical, polynomial, and nested composition.

Across the 16 paired workload/seed cases per budget, at `1e-4` C versus A has recovery wins/losses/ties of **3/0/13 at 3 seconds** and **1/0/15 at 10 seconds**. B versus A is 1/0/15 and 0/0/16. These are exploratory counts with only two datasets per workload, not statistical confirmation. C's clear initial-stage numerical successes are concentrated in the three 2-variable families where construction succeeds. The more complex workloads show no recovery gain in this sample.
Held-out interpolation-MSE paired wins/losses/ties versus A are B 11/5/0 at 3s and 14/2/0 at 10s; C 10/6/0 and 14/2/0; D 5/1/10 at both budgets. D is not compute-matched: it uses about 1.36s on successful 2-variable construction and about 0.8s on log/radical fallback, leaving most of each nominal allowance unused.

An intentionally incorrect trigonometric control replacing `sin(c*x0*x1)` by `c*x0*x1` passes joint `1e-4` on **2/2 unique fresh trig dataset pairs** at each budget; each control is repeated after the four paired arms, so the four executions per dataset are not independent. Its median interpolation MSE is `3.41e-9`. The control is scored after search and never supplied to selection. This is direct evidence that the benchmark's numerical threshold can classify a mathematically wrong expression as recovered on this input range. Numerical recovery must be reported separately from equation recovery.

## PR #140 archive recount

Counts below are joint training and held-out interpolation MSE. Each triplet is A/B/C. Log/radical has 30 datasets; mixed has 40; polynomial, nested, and Feynman-shaped each have 20; fitted compound, nonlinear product, and transcendental have 20 each. The 30-row log/radical count is retained as specified in the corrected V2 plan.

| Workload | `1e-4` A/B/C | `1e-6` A/B/C | `1e-8` A/B/C | `1e-12` A/B/C | C generation-zero best at `1e-12` | C-only `1e-12` additions |
|---|---:|---:|---:|---:|---:|---:|
| Feynman-shaped 5 variable | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0 | 0 |
| Fitted compound | 3/3/3 | 0/0/0 | 0/0/0 | 0/0/0 | 0 | 0 |
| Log/radical | 4/4/7 | 0/0/5 | 0/0/5 | 0/0/5 | 5 | 5 |
| Mixed interaction | 27/26/40 | 0/0/1 | 0/0/1 | 0/0/1 | 1 | 1 |
| Nested composition | 0/0/0 | 0/0/0 | 0/0/0 | 0/0/0 | 0 | 0 |
| Nonlinear product | 2/2/2 | 0/0/0 | 0/0/0 | 0/0/0 | 0 | 0 |
| Polynomial | 5/5/5 | 3/3/3 | 2/2/2 | 1/1/1 | 0 | 0 |
| Transcendental | 19/19/20 | 1/1/0 | 0/0/0 | 0/0/0 | 0 | 0 |

The six C-only additions at `1e-12` are exactly the mixed 1/40 and log/radical 5/30 cases in the table. `generation_zero_best` is the recorded best after initial population preparation; archived raw constructor outputs and all generation-zero individuals were not retained, so attributing those six to construction specifically would exceed the evidence.

## Benchmark protocol

The benchmark uses eight coefficient-randomized synthetic equations: linear, 3-variable polynomial, rational, trigonometric interaction, nested composition, log/radical, exponential product, and a 5-variable Feynman-shaped rational/nonlinear law. Each workload has two paired dataset/coefficient seeds and is run at 3- and 10-process-CPU-second ceilings. This is a feasibility and mechanism screen, not confirmatory evidence. Coefficients are generated from each dataset seed. Each workload receives two of the three deterministic input distribution modes across its paired seeds: uniform, average of two uniform draws, and clipped normal.

Training has 128 rows (256 for the 5-variable case). The interpolation, valid extrapolation, and additional identity-challenge datasets each have 256 rows and separate derived seeds. Assessment rows are created only after the search and training-only selection have finished. The extrapolation ranges stay in the target equations' real domains. The grammar is `+,-,*,/,sin,cos,exp,log,sqrt`, with expression limits of 31 nodes and depth 8, and constants bounded to `[-2,2]`.

Arms: A ordinary evolution; B ordinary evolution with PR #132 final refinement; C the same refinement plus two constructive initial slots and ordinary random slots for the rest of the population; D constructor plus public `fitConstants()` selection, without evolution. The constructor uses a separate seed derived from the search seed. For D, fitted constructed candidates are selected only by training MSE, then node count and expression text. A/B/C use paired search seeds and rotate their execution order with D. The 3-second and 10-second evolutionary runs stop at a publication boundary with a 0.8-second reserve for shutdown/refinement. Actual process CPU and elapsed time are recorded; no post-hoc time normalization is applied.

Optimized strict-FP build command:

```sh
g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off -I genetik \
  benchmarks/engineering/equation_discovery_20261221/driver.cpp \
  -o /tmp/genetik-equation-discovery
python3 benchmarks/engineering/equation_discovery_20261221/run.py \
  /tmp/genetik-equation-discovery
python3 benchmarks/engineering/equation_discovery_20261221/analyze.py
python3 benchmarks/engineering/equation_discovery_20261221/stage_thresholds.py
g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math -ffp-contract=off -I genetik \
  benchmarks/engineering/equation_discovery_20261221/symbolic_assess.cpp \
  -o /tmp/genetik-symbolic-assess
/tmp/genetik-symbolic-assess \
  benchmarks/engineering/equation_discovery_20261221/results/runs.tsv \
  benchmarks/engineering/equation_discovery_20261221/results/symbolic.tsv
python3 benchmarks/engineering/equation_discovery_20261221/test_scoring.py
```

The matrix was run serially on an 8-core ARM Cortex-A78AE Jetson-class host. Process CPU is the child user plus system CPU measured outside the driver; `search_cpu_s` is the driver's internal search/constructor/fitting CPU before retrospective stage scoring. Compilation is excluded from the per-search budgets, while executable startup and all search-internal initialization/fitting are included. Total process CPU was 585.23 seconds across 128 runs: A 187.01s, B 189.09s, C 189.48s, D 19.66s. D leaves most of its nominal allowance unused. The maximum measured process CPU was 9.61s at the 10s cap; maximum elapsed was 9.62s.

Across all budgets, the ordinary loss-attempt/candidate-evaluation/published-generation totals were A 3,041,402 / 104,112 / 2,137; B 3,066,707 / 103,824 / 2,131; C 2,556,188 / 86,256 / 1,765; D 1,204 fit loss attempts / no evolutionary candidate evaluations or generations. B and C consumed 38,149 and 36,611 final-refinement loss attempts respectively. C has less evolutionary work than A/B under the same wall-clock ceiling because successful construction uses about 1.34 CPU seconds before evolution; five-family fallbacks can also spend about 0.8 seconds before ordinary search starts.

## Results and stage attribution

The machine-readable `results/summary.tsv` contains per-workload/per-budget/per-arm threshold counts, median training/interpolation/extrapolation/identity MSE, normalized interpolation RMSE, complexity, candidate/loss/generation/refinement work, constructor counts, CPU, and fallback status. `results/stage_thresholds.tsv` and `results/stages.tsv` retain raw constructor outputs, ordinary raw initial candidates, fitted/selected construction candidates, prepared generation-zero candidates, every published-generation best snapshot, and final returned models. The wrong trig control is excluded from candidate attribution.

At `1e-4`, the first retained qualifying stage across all workloads is `raw_constructed` in 12 of C's 32 runs (the same six successful 2-variable dataset cases repeated at two budgets). C has four additional runs first qualifying at an evolved best and two at final refinement. A first qualifies at an evolved best in 14 of 32 runs; B in 14 at an evolved best and one only in final refinement. D first qualifies in six raw constructed cases and has no evolutionary stages. These are retrospective score checks on retained expressions; callback snapshots capture each published best, not every generated or rejected proposal. We cannot count useful structures that were generated and discarded inside an unpublished generation.

No recorded stage snapshot had the target structural key, and the final symbolic pass proved none of the 128 results equal to a target; unresolved cases may still be mathematically equivalent because the comparator does not cover the nonlinear grammar. The stricter fresh-matrix results are sparse: at 10 seconds C has 2/2 linear cases at `1e-12`, one rational case at `1e-8`, and one trigonometric case at `1e-8`; no other workload reaches `1e-8`. At 3 seconds C has 2/2 linear cases at `1e-12`, one rational case at `1e-8`, and one trigonometric case at `1e-6`. No arm gets any nested or polynomial case to `1e-4` in this two-seed sample. Extrapolation can be substantially worse than interpolation: the 10s polynomial median extrapolation MSE is about `0.069` for all three evolutionary arms despite interpolation medians below `0.001`; one A/B/C polynomial result each is invalid on the extrapolation set. A/D's no-candidate resource fallbacks are recorded as `inf`, not mathematical predictions.

### Equivalence disposition

The repository facilities reviewed were `ExpressionParsing.hpp` for parsing, `Expression::evaluate()` and `sameRepresentation()` for executable predictions/identity, `SymbolicExpression::simplify()` for bounded exact transformations, `SymbolicAlgebra.hpp::compareSymbolicPolynomials()` for conservative mathematical comparison, and the public `RegressionProblem`, `TrainingObjective`, and `fitConstants()` APIs. The benchmark reuses the parser, expression evaluator, symbolic polynomial comparator, regression objective and fitting APIs. The general simplifier is available but not used as a complete equivalence oracle: it is bounded/partial and must preserve assumptions and domains. Numerical threshold scoring is implemented locally as a small deterministic helper because the archived scorer is specific to its qualification format. It proves only exact represented identity or supported polynomial equality with no assumptions; a distinct supported polynomial is marked disproved; unsupported nonlinear/rational cases are unresolved. Among 128 final returned rows, **0 are proved, 1 is disproved, and 127 are unresolved**; none has the exact same parse-tree representation as its generating expression. This does not imply the unresolved expressions are unequal. The one supported disproof is mathematical-polynomial dissimilarity, not a claim about arbitrary binary64 evaluation. Numerical MSE is reported separately and never upgrades a symbolic disposition.

## Representative equations

A successful constructed linear result at 3s was:

```text
Target: 0.46182799056495205*x0 + 0.64432595935233694*x1 + 0.88018168336128255
C result: ((((((x0 * sin(1.0)) + x1) * 0.21993260260933245) * (exp(cos(1.0)) / 1.0)) + ((((x1 / cos(1.0)) + x0) * 0.053031989804443749) * exp((1.0 / sqrt(1.0))))) + 0.88018168336128255)
Training/interpolation MSE: 3.15e-33 / 2.32e-33; 31 nodes, depth 8.
```

This is a numerical fit, not a proved compact symbolic recovery. A 10s nested-composition baseline example remained a complex approximation (training/interpolation MSE `5.87e-4 / 1.32e-3`):

```text
(sin(((exp(sin((x0 * x1))) * (cos(x0) + (x2 * 0.875))) * sin(0.375))) * exp(((x0 * (-0.5625)) * ((0.9375 * 1.3125) * x2))))
```

## Engineering assessment

1. **Hybrid constructive initialization, made dimension-aware.** It has direct evidence of initial-stage gains on the supported 2-variable linear/rational/trigonometric cases and produced all six archived `1e-12` C-only outcomes by generation zero. In this matrix it also returns useful trig candidates, but the explicit wrong control shows `1e-4` alone is not equation evidence. The immediate measured limit is resource fallback: 20/32 C runs return `resource_limit`, including every tested 3-/5-variable case and log/radical. Future construction work should preserve normal random slots and validate exact symbolic or much stricter held-out behavior.
2. **Variable-subset construction as the next focused architecture test.** The current initializer's feature/pair feasibility is already a clear bottleneck on 3-/5-variable cases; a bounded subset strategy could test small variable groups then compose candidates without lifting the whole feature workspace. This is a hypothesis, not a demonstrated recovery gain, and needs a matched-CPU ablation against C and a random-subset control before implementation.
3. **Keep final refinement; improve constant optimization only with structural evidence.** B often improves held-out MSE versus A (at 10s it wins 14 and loses 2 of 16 paired cases) but adds no total `1e-4` recoveries at 10s in this sample and seldom reaches the stricter thresholds. This points to coefficient fitting quality as a separate benefit from structural discovery. Further operator/mutation variants rank below these options: no target-shape match was observed, and prior mutation/selection investigations did not show repeatable gains.

The priority next experiment should be a bounded variable-subset constructive initializer versus the current C and a matched-cost random-subset control, at the same 10s total CPU cap on at least 20 fresh independent datasets for the 3-variable polynomial, nested, exponential-product, and 5-variable Feynman-shaped families. Keep the final-refinement policy identical, generate assessment only after training selection, and report constructor fallback, strict and `1e-4` recovery, extrapolation invalids, symbolic disposition, and per-stage CPU. Treat a useful result as at least five net additional joint `1e-4` recoveries over B across the difficult-family set, with no workload losing more than two recoveries and a strict held-out-error improvement on at least two families; require a fresh confirm set before production integration. This is a proposed threshold for a future experiment, not evidence from this two-seed screen.

## Limitations

This is a two-seed-per-workload development screen, not a generalization or significance study. Dataset seeds were paired but workloads are not independent statistical units, and each seed appears at both budgets. The retained stage trace contains generation bests and initial candidates, not rejected proposals or every member of unpublished generations. The `1e-4` control demonstrates approximation risk; even stricter numerical agreement cannot prove symbolic identity. The symbolic comparer is intentionally incomplete and leaves nearly all nonlinear cases unresolved. CPU measurements are from a dynamic-frequency ARM host and should not be compared directly to other machine reports. Build time is not charged to search CPU. Peak RSS and allocation counts were not measured in this assignment.
