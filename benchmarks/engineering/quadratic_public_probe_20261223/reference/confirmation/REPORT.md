# Quadratic-refit confirmation: results and engineering decision

## Decision

The frozen confirmation qualifies the quadratic support/refit specialist (Q) for an **opt-in, polynomial-specific experiment**, but does not support changing Genetik defaults or replacing the general symbolic-regression search. Q recovered substantially more exact real polynomial identities than both the released-search arm (B) and matched random-basis refit (R). The signed-unit quadratic insertion arm (P) was strongest at the looser numerical thresholds, so Q's exact-identity advantage must not be presented as a general accuracy or general equation-discovery win.

No production code/default was changed. The results are a fresh-seed confirmation on previously studied synthetic workload families, not independent-family generalization and not a competitive-framework result.

## Design and execution

The pre-outcome freeze is [`FREEZE.md`](FREEZE.md), including the exact acceptance criteria. The schedule digest is `733799ebb383af02cbe28dd96944855f802a08356ccc3e2dcc966362e40d9b68`. It has 14 workloads, 20 independently seeded datasets per workload, and B/P/Q/R on each dataset: 280 paired dataset/search groups and 1,120 searches. New row/split/search seeds are disjoint from the retained prior screen. Arm order is balanced per workload. Every scheduled row was run once, serially, in frozen order.

The measured executable used GCC 13.3.0 on an AArch64 Jetson development system, with `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`, CPU affinity 0, and a 10 process-CPU-second cap per search. The driver digest before confirmation is recorded in [`results/build_sha256.txt`](results/build_sha256.txt). Search CPU includes the public API search, initialization, evolution, final refinement, Q/R proposal/refit and training-only selection as applicable. Process elapsed and supervisor elapsed are retained separately. Input generation and offline held-out scoring are outside the driver's CPU timer.

The schedule verification found 1,120 complete rows, no failed execution, no process-CPU cap overrun, no combined-work or loss-attempt violation, and no duplicate/missing arm binding. Total process CPU was **9,823.236 s** (B 2,449.312; P 2,452.126; Q 2,461.685; R 2,460.113). Maximum per-search process CPU was **9.808659 s**. Supervisor elapsed summed to **11,680.881 s**, maximum **12.387716 s**. Detailed raw accounting is in [`results/confirmation_runs.tsv`](results/confirmation_runs.tsv); the independent schedule/resource check is [`results/integrity_verification.txt`](results/integrity_verification.txt).

## Recovery results

Joint recovery means both training and independent interpolation MSE meet the threshold. Selection used training loss only; interpolation and wider-domain scoring happened after the selected expression was fixed. “Exact polynomial” means exact real-polynomial identity after expanding the printed expression and treating each printed binary64 coefficient as an exact rational. It says nothing about identical binary64 execution. Non-polynomial identities are unresolved by this polynomial checker.

| Arm | Joint ≤1e-4 | Joint ≤1e-6 | Joint ≤1e-12 | Exact real polynomial (140 polynomial cases) | Median nodes | Process CPU (s) |
|---|---:|---:|---:|---:|---:|---:|
| B — released search + final refinement | 112/280 | 47/280 | 32/280 | 1/140 | 24 | 2,449.312 |
| P — signed-unit quadratic insertion + search/refinement | **213/280** | **109/280** | 86/280 | 1/140 | 29 | 2,452.126 |
| Q — B + quadratic support proposal and retained-support refit | 171/280 | **123/280** | **118/280** | **70/140** | 23 | 2,461.685 |
| R — B + matched random-basis proposal/refit | 114/280 | 51/280 | 39/280 | 14/140 | 24 | 2,460.113 |

All 70 Q exact identities occurred in the six predeclared quadratic workloads (the other 20 polynomial cases are cubic guardrails). Primary exact identity was **Q 70/120, B 1/120, R 14/120, P 1/120**. The family counts were:

| Quadratic family | B | P | Q | R |
|---|---:|---:|---:|---:|
| poly2 | 1/20 | 1/20 | 12/20 | 2/20 |
| poly3_correlated | 0/20 | 0/20 | 12/20 | 4/20 |
| poly3_sparse | 0/20 | 0/20 | 11/20 | 5/20 |
| poly5_interactions | 0/20 | 0/20 | 7/20 | 0/20 |
| poly5_sparse | 0/20 | 0/20 | 15/20 | 3/20 |
| sparsepoly8 | 0/20 | 0/20 | 13/20 | 0/20 |

The family score sheet and every candidate disposition are in [`results/per_workload_summary.tsv`](results/per_workload_summary.tsv) and [`results/polynomial_dispositions.tsv`](results/polynomial_dispositions.tsv). P was materially better than Q on 1e-4 numerical recovery, including trigonometric, rational, nested, and exponential-product tasks; Q was materially better on strict polynomial identity and the 1e-12 joint endpoint. This is a distinction between a deliberately broad approximation strategy and fitting the correct polynomial support.

## Preregistered acceptance

The primary endpoint is exact identity on the 120 cases from the six quadratic workloads. Exact paired McNemar tests use only discordant dataset pairs. The two preregistered tests are Q versus B and Q versus R; Holm correction covers those two tests. The 95% intervals are workload-stratified paired bootstrap intervals over dataset units (20,000 fixed-seed replicates).

| Comparison | Q | Comparator | Q-only wins | losses | ties | Net | Two-sided exact p | Holm p | Stratified 95% CI, net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q vs B | 70 | 1 | 69 | 0 | 51 | +69 | 3.3881e-21 | 6.7763e-21 | [59, 79] |
| Q vs R | 70 | 14 | 56 | 0 | 64 | +56 | 2.7756e-17 | 2.7756e-17 | [46, 66] |

All predeclared criteria passed:

| Criterion | Result |
|---|---|
| At least 24 net exact gains over B and R | PASS: +69 and +56 |
| Holm-adjusted primary p-values below 0.05 | PASS: both below 7e-21 |
| Q beats B and R on all-workload joint 1e-12 count | PASS: 118 vs 32 and 39 |
| Q retains B's 1e-4 recovery in every family | PASS |
| Pooled median expression nodes Q/B ≤1.10 | PASS: 23/24 = 0.9583 |
| Every family's median interpolation and wider-domain MSE ratio ≤1.10 after 1e-12 floor | PASS |
| All 1,120 outcomes complete; no 10 s CPU cap overrun | PASS |

Machine-readable criterion outcomes are in [`results/acceptance_criteria.tsv`](results/acceptance_criteria.tsv); all additional paired endpoints and intervals are in [`results/all_paired_comparisons.tsv`](results/all_paired_comparisons.tsv).

## What changed the polynomial result

The retained-stage trace indicates that conventional evolution rarely produced exact coefficients on the exact polynomial support. Q generated quadratic proposals on all 280 cases; its retained-support refit succeeded on all 280, and 71 of the 140 polynomial cases had an exact refit expression before final training-only selection. Q selected 70 exact identities. One exact refit was not selected over the incumbent under Q's training rule. For comparison, Q's raw/prepared initial population contained exact polynomials in one primary case; its generation-zero and evolutionary snapshots each showed one. Therefore the large Q result is attributable to the post-search support proposal/refit, not initial-population exact hits or a changed evolutionary trajectory.

Q and R preserved the B search path, but the per-arm CPU cap means timed searches can stop at slightly different points. A fixed-work archived check verified matching B/Q/R underlying traces and state under the fixed comparison; timed outcomes are policy comparisons, not a proof of identical censored trajectories. Stage evidence only exposes retained candidates and snapshots; it cannot establish that an unobserved, rejected individual proposal never existed.

The secondary first-solve versus retained-support second-solve check used the same 280 fresh Q supports. Among the 140 polynomial datasets, exact identities were 52 from applying first-solve coefficients to retained terms and 71 after a second solve; the refit had 22 exact wins and 3 losses. Joint train/interpolation ≤1e-12 was 115/140 for both. This suggests the second solve changes coefficient exactness on an already successful support, while support selection is the larger effect. It does not show an end-to-end speedup or justify removing the second solve.

## Resource and initializer outcomes

The released constructor itself reported `resource_limit` on 240/280 B searches (all but the 20 poly2 and 20 lograd2 datasets). On 40 it reached bounded pair sampling. Q and R still produced all 280 proposals; their initializer status is reported separately from proposal/refit status. In P, the status string records the released-provider/control components and must not be collapsed into a single fallback boolean. Q's support refit succeeded on all 280; R had 248 successes and 32 coefficient-bound outcomes. Q selected the refit on 113 runs; R selected it on 15. See the raw status and stage-CPU columns in the result tables. Q/P/R's conservative workspace estimate peaked at 326,320 bytes in these recorded cases; it is an estimate, not peak allocator/RSS measurement.

The direct expanded target form exceeds the configured 31-node/depth-6 limits for 25 of 280 cases: 20 feynman5 and five sparse polynomial targets (one poly3_sparse, two poly5_sparse, two sparsepoly8). These cases remain in the denominator. This direct-form check does not rule out a smaller equivalent representation.

## Independent scoring, generalization, and limits

The separate C++ evaluator reconstructed training, interpolation, and wider-domain rows from the frozen seed/sampling rules and re-evaluated selected, baseline, and refit expressions. For all selected models, its training/interpolation/wider MSE agrees with the driver's recorded values within the declared replay tolerance; no replay mismatch was found. There were no invalid interpolation or wider predictions in the selected outcomes. Full outputs are in [`results/independent_score_replay.tsv`](results/independent_score_replay.tsv). The wider domain overlaps the training interval and therefore is not pure extrapolation.

The independent score replay confirmed the written data association, but synthetic data do not establish symbolic equivalence for non-polynomial forms. No target reference or held-out data were used in model selection. The result families were previously investigated; this is fresh dataset/seed confirmation for those families, not confirmation on new mathematical families.

The experiment uses an absolute 1e-12 training-MSE admission rule for Q/R refits. Its unit sensitivity is documented in [`results/scale_sensitivity_secondary.tsv`](results/scale_sensitivity_secondary.tsv). That secondary arithmetic rescales fixed predictions; it is not a retrained result. The driver also caps process CPU; the four arms consume very similar CPU totals, with Q/R roughly 0.5% above B. No allocator-instrumented peak RSS was recorded, and the reported workspace is only the provider's conservative estimate. The one-search CPU throughput values are not a fair general-purpose ranking because Q is specialized for polynomial models and P intentionally supplies a broad polynomial feature basis.

## Engineering recommendation

Do not alter defaults. The most defensible next step is a separate **optional quadratic-polynomial fitting path** with an explicit applicability/representability gate and ordinary-evolution incumbent fallback. Keep its benchmark qualification separate from general symbolic regression. Before production integration, test stable coefficient recovery on noisy, correlated, ill-conditioned, near-constant, and out-of-basis polynomial data; use normalized/scale-aware acceptance while retaining training-only selection; characterize constant limits and expression budget; then validate public API CPU savings and model-selection behavior. The current Q result supports exact polynomial structure recovery, but its fixed absolute threshold and same-family benchmark history do not establish a safe general initializer.

## Reproduction

See [`REPRODUCE.md`](REPRODUCE.md). The raw primary TSV and schedule digest are preserved unchanged. The prior 70-pair screen and its offline coefficient refit are retained as development evidence only in the same `results/` directory.
