# Fresh quadratic-refit confirmation results

The 1,120-run schedule was fully locked before this analysis. All result selection used training MSE only. Interpolation and wider-domain rows were evaluated after the candidate was selected. The wider domain overlaps the training interval and is not pure extrapolation.

## Frozen design and execution

- 14 workloads × 20 independently seeded datasets × four arms B/P/Q/R = 1,120 searches; one search seed per dataset and arm.
- Strict optimized Release build, GCC 13.3.0, AArch64 Jetson, single CPU affinity (CPU 0), 10 process-CPU-second arm cap.
- Total process CPU: 9823.236 seconds; total measured single-search CPU by arm: B 2449.312s (median 8.867s), P 2452.126s (median 8.873s), Q 2461.685s (median 8.893s), R 2460.113s (median 8.893s).
- Completed rows: 1120; execution failures: 0; CPU cap violations: 0; max search CPU: 9.808659s; sum of per-run supervisor elapsed: 11680.881s.
- B uses released initializer plus evolution and final refinement. P is signed-unit quadratic insertion plus evolution/refinement. Q/R preserve B's search path, then run a separate quadratic/random monomial proposal and support refit; they select that result only when training loss is strictly lower and at most 1e-12.
- Exact polynomial classification treats each printed binary64 coefficient as an exact rational and proves equality of the represented real polynomial. It does not prove equal strict binary64 evaluation. Non-polynomial identities remain unresolved by this checker.

## Aggregate outcomes

| Arm | joint 1e-4 | joint 1e-6 | joint 1e-12 | exact real polynomial (140 poly cases) | correct support, coeffs differ | median nodes | total CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| B | 112 | 47 | 32 | 1 | 6 | 24.0 | 2449.312 |
| P | 213 | 109 | 86 | 1 | 52 | 29.0 | 2452.126 |
| Q | 171 | 123 | 118 | 70 | 44 | 23.0 | 2461.685 |
| R | 114 | 51 | 39 | 14 | 8 | 24.0 | 2460.113 |

Primary 120 quadratic identity cases: Q exact 70 / 120, B 1 / 120, R 14 / 120. Q net gains: 69 vs B and 56 vs R.
Q versus P approximation tradeoff: at joint 1e-4 Q=171, P=213; at joint 1e-12 Q=118, P=86.

## Target representability under configured limits

The dataset-specific target expressions were checked against 31 nodes and depth 6. 25 of 280 printed target forms exceed one of those direct-expression limits; 5 are in the polynomial families, of which 5 are in the primary 120-case quadratic endpoint. These cases remain in every scheduled denominator as preregistered. An expanded target form over the configured limit does not rule out a smaller algebraically equivalent expression; exact identities are still classified on all cases.
Per-workload out-of-limit counts: feynman5 20, poly3_sparse 1, poly5_sparse 2, sparsepoly8 2. See results/target_feasibility.tsv for every dataset, direct node/depth count and parser rejection reason.

## Primary paired tests and criteria

| Comparison | Q successes | comparator | Q-only wins | losses | ties | net | exact McNemar p | Holm-adjusted primary p | stratified 95% CI net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q vs B | 70 | 1 | 69 | 0 | 51 | 69 | 3.38813178902e-21 | 6.77626357804e-21 | [59, 79] |
| Q vs R | 70 | 14 | 56 | 0 | 64 | 56 | 2.77555756156e-17 | 2.77555756156e-17 | [46, 66] |

The bootstrap resamples paired dataset units within each workload stratum (20 per family, 20,000 replicates, fixed seed), then sums paired recovery differences. The exact McNemar tests use discordant pairs only. Holm is applied to the two preregistered primary tests Q-vs-B and Q-vs-R. The six polynomial families are previously studied workload definitions, so this is fresh-seed confirmation, not new-family validation.

Acceptance criteria:
- PASS — Q exact polynomial net gain >=24 vs B: 69
- PASS — Q exact polynomial net gain >=24 vs R: 56
- PASS — Q vs B exact McNemar Holm p < .05: 6.77626357804e-21
- PASS — Q vs R exact McNemar Holm p < .05: 2.77555756156e-17
- PASS — Q joint 1e-12 count exceeds B: 118 vs 32
- PASS — Q joint 1e-12 count exceeds R: 118 vs 39
- PASS — Q retains B 1e-4 count in every family: True
- PASS — Q pooled median nodes <=1.10x B: 0.958333333333
- PASS — Q every-family interpolation median <=1.10x B: []
- PASS — Q every-family wider median <=1.10x B: []
- PASS — complete matrix with successful executions: 1120 rows; failures=0
- PASS — all searches within 10 CPU seconds: violations=0

## Workload detail

See results/per_workload_summary.tsv for per-workload 1e-4/1e-6/1e-12 joint recovery, exact polynomial/support counts, raw and normalized train/interpolation/wider errors, CPU, node/depth, candidate and structure counts, refit selection, resource statuses, and invalid assessment evaluations.

## Stage attribution

See results/exact_stage_dispositions.tsv and stage_summary.tsv. Stage observations distinguish raw initial candidates, prepared generation-zero candidates, generation-zero best, evolutionary incumbent, baseline final refinement, post-search quadratic proposal, support-refit result, and selected expression. Only retained expressions and the generation summary are visible; rejected/uncommitted individual proposals are not captured by this benchmark driver. A not-observed target component is not proof that no rejected proposal ever contained it.

## Direct coefficient versus second-refit (secondary; after primary lock)

On 280 fresh Q supports, first-QR coefficients produced 52 exact identities and the second retained-support refit produced 71 among 140 polynomial datasets; among the primary 120 quadratic cases counts were 52 and 71. Across primary quadratic cases, the refit had 22 exact wins and 3 losses; over all 140 polynomial cases it had 22 wins and 3 losses. Joint train/interpolation <=1e-12 among all 280 fixed supports was 115 direct and 115 refit; at <=1e-4 it was 238 and 238. The polynomial-only 140-case counts are <=1e-12 115/115 and <=1e-4 118/118. Full records are in results/fresh_direct_vs_refit.tsv. This is a fixed-support offline comparison and is not an end-to-end search comparison.

## Cost and limitations

- CPU includes public symbolicRegression, its initializer/evolution/final refinement, and Q/R's post-search proposal/refit and final training selection. Input generation, process startup, and offline held-out scoring are outside the driver's search CPU timer; per-run supervisor elapsed includes process startup and scoring.
- The reported workspace is the proposal/refit conservative estimate; the released provider does not expose a compatible peak allocator measurement. No allocator instrumentation was used in headline timings.
- Bounded wall clock at 10 CPU seconds can stop equivalent Q/R public searches at slightly different points due runtime variation. Their fixed-work trajectory equivalence was checked on archived cases; timed outcome differences are reported as configured-policy comparisons.
- Accepted refit selection is governed by an absolute training MSE threshold. Scale-sensitivity arithmetic is secondary and uses fixed recorded predictions, not retraining; it is not evidence that rescaled training would produce the same models.
- All polynomial identity outcomes are real-polynomial proofs from the printed expression grammar. They are distinct from binary64 execution equivalence. Numerical agreement on non-polynomial workloads is not described as symbolic equivalence.

## Reproduction

Build and rerun commands, including the schedule digest, are in REPRODUCE.md. Raw primary rows are unchanged in results/confirmation_runs.tsv; SHA-256 is recorded alongside. No production code or defaults were changed.
