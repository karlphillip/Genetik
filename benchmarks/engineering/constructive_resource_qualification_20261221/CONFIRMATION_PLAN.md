# Frozen confirmation plan — resource-efficient constructive initializer

Frozen before any new confirmation run. Source base: `9ad6f5d21f4142f2928ecf7a1a70624696b0ce38`. Prototype under qualification: the exact `genetik/ConstructiveInitializer.hpp` and contract-test changes from preserved experiment commits `75847ad0` and `8321d87b` (no later algorithm edits planned).

## Arms and budgets

All runs use the public `symbolicRegression()` API, strict optimized floating-point build, one process at a time, fixed 10.0 process-CPU-second outer budget including construction, initialization, fitting, evolution, and final refinement. Run A: ordinary search plus the same final-refinement configuration, no provider. Run B: released/origin-main constructive provider plus refinement. Run C: resource prototype plus refinement. Each arm uses paired, independently generated training and held-out datasets and the same search seed. Training rows alone reach provider/search/objective; held-out rows are used only after `symbolicRegression()` returns. Arms are run in forward order on even dataset indices and reverse order on odd indices. No parameters or seeds will be changed after viewing confirmation outcomes.

If differential validation finds a changed sampling distribution on any case where both constructors previously completed, add D as a matched-cost control before confirmation. Current code inspection suggests direct pair sampling uses the same feature-index RNG, rejection rule, sorting, duplicate multiplicity, pair score and heap ordering whenever both paths fit; the prototype changes eligibility only where the released implementation preflight-falls back, and may cap requested samples by remaining work. This claim will be checked against exact ordered output on every overlapping successful fixture before final freeze.

## Workloads and sample sizes

Fresh independent dataset seeds; independent search seeds; no reuse of prior dataset seed ranges. Counts: mixed interaction 40; log/radical 30; polynomial 20; transcendental 20; fitted compound 20; nested composition 20. Additionally, 10 paired datasets each for representative three-variable nonlinear product and five-variable Feynman-shaped guardrails. The latter are explicit fallback checks, not expected constructor wins. The full primary matrix is 150 dataset pairs × 3 arms = 450 invocations. Each invocation has 10 process CPU seconds. If resource exhaustion prevents completing the declared matrix within the task allowance, stop at a complete workload boundary and report the incomplete set, without replacing seeds.

## Fixed settings

Grammar: the same broad arithmetic/unary grammar as the earlier study (`+,-,*,/,sin,cos,exp,log,sqrt`), binary64 strict arithmetic, per-problem limits and training distributions specified by the runner. Population, fit configuration, final refinement reserve, constructor configuration (six feature nodes, two slots, beam width 4, pool 320, retained products 96, 64 MiB, 100,000,000 work units, 2,000,000 pair cap, 100,000 template cap), dataset generation rules and search seed mapping are fixed in the C++ driver. Test data uses an independent seed and is inaccessible to fitting/selection.

## Primary outcome and acceptance

Numerical recovery requires both training MSE and held-out MSE ≤ `1e-4`; this is not symbolic-equivalence evidence. Primary comparison is C versus A on the 40 mixed datasets: at least 8 net additional recoveries and a two-sided exact McNemar p-value < 0.05. Guardrails: no family may lose more than one net recovery versus A; on any family with at least five A recoveries, median held-out MSE regression must be ≤10% (relative, with absolute differences also shown); no unexplained change on previously supported cases, disabled-path output/work/RNG must be identical; six-node construction must succeed within the stated caps on representative two-variable datasets, and median successful initialization CPU ≤2s on two-variable workloads. Log/radical is secondary. Any acceptance failure means no production PR.

Paired results will include four-cell outcomes, two-sided exact McNemar p-values and exact Clopper–Pearson intervals for C-only probability among discordant pairs. Workload family results remain separate; no pooled significance claim. Held-out MSE distributions and all individual losses will be reported. Allocation instrumentation is separate from timing. RSS will be sampled at 5ms and called sampled peak; workspace estimate and allocation diagnostic are reported separately.
