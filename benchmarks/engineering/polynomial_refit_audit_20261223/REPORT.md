# Independent polynomial refit: Jetson development result

## Decision

The independent, training-only polynomial refit (Q) passes the assignment's **proposed development screen** for a fresh confirmation study. It improved strict joint training/interpolation recovery over the corrected released baseline (B) and matched random-basis refit (R), and established exact real-polynomial identities on 20 of the 35 polynomial datasets. It did **not** maximize the looser 1e-4 recovery count: signed-unit insertion P reached 55/70, versus 44/70 for Q. Q was deliberately conservative and only replaced B if a legal coefficient-refitted candidate had strictly lower training MSE and training MSE <= 1e-12.

This is not confirmation evidence. The 70 paired datasets/seeds are reused development inputs; there are five per workload, and Q/R's extra refit is a post-search diagnostic policy. The outcome justifies a predeclared fresh confirmation, not a production change or a general claim about symbolic regression. No production source, default, PR, or historical result was changed.

## Provenance and environment

- Published assignment branch: `codex/polynomial-refit-audit-20261223`, exact source commit `3200a16e927e9f50746443977122ac5ae84409b3`.
- Worktree base: current `origin/main`, `af87452c95fe24a72ca93553be9a00dd29b75bac8`.
- Replayed prior challenger source: `85fa540069680c27e5e220ecbd2e1d0cd8cd7d52`.
- Target: Jetson Orin NX, ARM64, GCC 13.3, optimized Release with `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`.
- All new timed runs are serial. No target, held-out rows, or target-family labels were passed to proposal generation, coefficient fitting, or model selection. Test scoring occurs after the candidate choice is locked.

The evaluation workloads and five dataset/search-seed pairs per workload are copied from the earlier `development_10s.tsv`. They are therefore a development replay, not an independent sample. The 14 families are `poly2`, `lograd2`, `poly3_sparse`, `poly3_correlated`, `nested3`, `exp_product3`, `rational3`, `trig3`, `feynman5`, `sparsepoly8`, `outclass3`, `poly5_sparse`, `poly3_cubic`, and `poly5_interactions`.

Two earlier partial pilot outputs are retained as `results/pilot_partial_old_allowance.tsv` and `results/pilot_partial_refit_accounting.tsv`. They exposed harness accounting issues and are excluded from the completed 280-run comparison and its summary statistics.

## Independent reproduction and defects found

I rebuilt the refit replay on the Jetson from the exact pinned challenger source, regenerated its synthetic splits, and compared the full 420-row output byte-for-byte with `results/jetson_replay_final.tsv`. It matched. The replay verifies the previous saved B scores and reproduces the archived P/R refits. Across 35 polynomial targets, Pfit has the expected 20 exact real-polynomial identities, 10 correct-support coefficient differences, and five different-support results. Rfit has three exact identities. Exact means equality after expansion over the real numbers with each printed binary64 literal interpreted as its exact rational value; it does not assert identical binary64 execution.

The audit reproduced these benchmark defects in the previous challenger screen:

1. Its purported compact C path called the released provider, as B did. B/C had identical provided initialization and generation-zero RNG fingerprints in 14/14 pilot and 70/70 primary pairs. Final expressions were identical in 65/70 primary pairs. The old C observations are not evidence about the compact constructor.
2. Its time callback returned `true`, which means genuine cancellation in the public API. The cancelled result skips final refinement. All 420 old challenger rows had zero refinement attempts. In contrast, the older compact study recorded nonzero refinement work in 1,152/1,200 rows.
3. The old primary `poly5_interactions` result was 1/5 for P and 0/5 for A/B/C/R. The retained per-run data confirms that discrepancy with the earlier handoff summary.

The corrected public-API driver uses the supported phase evaluation-limit stop at a generation boundary, restores the normal phase limit, and returns `false` from the snapshot callback. Contract checks produced positive refinement work (48 attempts) for an eligible nonzero incumbent, skipped it for an exact training fit (0), and separately verified that explicit cancellation remains `cancelled` with 0 refinement attempts. Fixed-work checks confirm that Q and R preserve B's raw/prepared population hashes, generation-zero state, generation trace, work, candidate count and final RNG state on three representative workloads. P preserves generation-zero RNG state but intentionally changes the population and trace.

## Earlier compact result reconciliation

The original 1,200-run compact comparison was recomputed from its retained raw records, including the omitted D result. At joint train/interpolation MSE <= 1e-4, counts were A 101/240, B 99, C 187, D 190, E 169. At thresholds 1e-6, 1e-8, and 1e-12, respectively:

| Arm | Joint 1e-6 | Joint 1e-8 | Joint 1e-12 | CPU s (sum / 240) | Nonzero final refinements | Median nodes |
|---|---:|---:|---:|---:|---:|---:|
| A conventional | 33 | 29 | 27 | 2276.035 | 240 | 24 |
| B released initializer + refinement | 34 | 30 | 27 | 2248.450 | 236 | 24 |
| C compact constructor + refinement | 91 | 66 | 57 | 2154.854 | 225 | 23 |
| D one-slot compact portfolio | 89 | 67 | 59 | 2131.064 | 221 | 23 |
| E random constructor + refinement | 79 | 54 | 46 | 2207.471 | 230 | 27 |

Every arm had 240 runs with a nominal 10 CPU-second limit. One E run reached 10.041808 CPU seconds; the other 1,199 did not exceed 10. C and D's gains came with evidence of a separate complexity/generalization tradeoff; this table is historical development evidence, not the current Q comparison. D's released construction slot fell back in 240/240 runs, so it was effectively a compact-only one-slot portfolio. C versus D at 1e-4 was 10 wins, 13 losses, 217 ties (two-sided exact McNemar p=0.678). These original records remain unchanged in `results/compact_confirmation_10s.tsv` and their derived reconciliations.

## New comparison policy

All arms used the same 14 workloads, training/test splits, grammar, limits, seeds, search configuration, final-refinement policy, and 10 process-CPU-second arm cap:

- **B:** released initializer, ordinary evolution, final refinement.
- **P:** the prior signed-unit quadratic polynomial insertion, with the corrected non-cancellation stop.
- **Q:** B unchanged through evolution/final refinement. Then independently form the same training-derived polynomial support as P, solve coefficients again on the retained signed-unit terms, enforce grammar and constant bounds, and replace B only if the ordinary training objective is strictly lower and <=1e-12. No extra intercept or terms are introduced.
- **R:** Q's same fitting and selection rule on a deterministic random monomial support with the same basis count, proposal path, solver, row access, and limits.

Q and R do not alter the evolution RNG stream or insert a candidate into evolution. All extra feature/QR work is counted against the existing 100M initializer work limit with a 2M reserve; every full training-objective proposal evaluation is included under the 600,000 loss-attempt ceiling. Final refinement retains a 1,200-attempt reserve and 400 per-structure cap. Invalid, rank-deficient or out-of-bound fits are declined, never clipped. Every selected expression is scored on training before held-out assessment. The wider-domain set uses the historical 1.25-scaled interval, which overlaps the training interval; it is not pure extrapolation.

The source `run_matrix.py` uses a rotating BPQR order across the 70 pairs. It records process CPU from just before `symbolicRegression()` through the Q/R proposal and training-only selection, including initializer, evolution and final refinement. Held-out scoring is after this timed interval and cannot affect the choice. This single-process CPU measurement does not include unrelated system work.

## Results

### Overall joint recovery

Joint recovery requires both training and interpolation MSE to be at or below the threshold.

| Arm | 1e-4 / 70 | 1e-6 / 70 | 1e-12 / 70 | Exact real polynomial identities / 35 | Median CPU s | Maximum CPU s | Median selected nodes |
|---|---:|---:|---:|---:|---:|---:|---:|
| B | 24 | 7 | 7 | 1 | 8.857 | 9.390 | 23 |
| P | 55 | 28 | 21 | 1 | 8.878 | 9.337 | 29 |
| Q | 44 | 30 | 30 | 20 | 8.889 | 9.523 | 21 |
| R | 25 | 9 | 9 | 4 | 8.882 | 9.585 | 23 |

P/Q proposals have identical signed-unit expressions in 70/70 cases where both succeeded. Q's second solve changed coefficients, not support. Q refit was accepted in 30 cases at the strict training threshold; 20 of those are exact real-polynomial identities. The remaining exact polynomial support results have coefficient differences. The exact dispositions of all recorded generation-zero, evolution, baseline-final, proposal, refit, and selected expressions are in `results/symbolic_dispositions.tsv`.

### Per-family joint recovery and returned complexity

Each family has five datasets. Entries are `B / P / Q / R`; the final column is Q's median node count relative to B.

| Workload | 1e-4 | 1e-6 | 1e-12 | Median nodes B → Q |
|---|---:|---:|---:|---:|
| exp_product3 | 0 / 4 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 19 → 19 |
| feynman5 | 2 / 2 / 2 / 2 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 19 → 19 |
| lograd2 | 4 / 2 / 4 / 4 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 19 → 19 |
| nested3 | 0 / 2 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 28 → 28 |
| outclass3 | 3 / 5 / 3 / 3 | 0 / 1 / 0 / 0 | 0 / 0 / 0 / 0 | 25 → 25 |
| poly2 | 2 / 5 / 5 / 2 | 2 / 5 / 5 / 2 | 2 / 3 / 5 / 2 | 20 → 21 |
| poly3_correlated | 2 / 5 / 5 / 2 | 1 / 4 / 5 / 2 | 1 / 3 / 5 / 2 | 21 → 13 |
| poly3_cubic | 2 / 2 / 2 / 2 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 25 → 25 |
| poly3_sparse | 3 / 5 / 5 / 3 | 2 / 4 / 5 / 2 | 2 / 3 / 5 / 2 | 24 → 15 |
| poly5_interactions | 0 / 5 / 5 / 0 | 0 / 4 / 5 / 0 | 0 / 4 / 5 / 0 | 23 → 31 |
| poly5_sparse | 2 / 5 / 5 / 2 | 1 / 5 / 5 / 1 | 1 / 5 / 5 / 1 | 25 → 21 |
| rational3 | 3 / 5 / 3 / 3 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 21 → 21 |
| sparsepoly8 | 1 / 4 / 5 / 2 | 1 / 4 / 5 / 2 | 1 / 3 / 5 / 2 | 24 → 15 |
| trig3 | 0 / 4 / 0 / 0 | 0 / 1 / 0 / 0 | 0 / 0 / 0 / 0 | 21 → 21 |

Q preserves every B family count at 1e-4 and raises recovery on four quadratic families. It does not improve the non-polynomial workloads. On `poly5_interactions`, its exact recovered expression is larger (31 vs B's median 23 nodes), matching the target's six-term structure. The global median node count falls from 23 to 21. Across all paired runs, median Q/B interpolation and wider-domain MSE ratios are effectively 1 outside polynomial workloads, apart from feynman5 (1.033 interpolation, 1.078 wider). On the four quadratic families the Q medians are orders of magnitude lower. `results/per_workload_summary.tsv` gives each family/arm's median training, interpolation, wider-domain MSE, CPU, nodes, and joint counts; `results/stage_scores.tsv` retains the stage-by-stage measurements.

### Paired results and uncertainty

Paired win/loss/tie counts refer to Q versus the named arm on the same 70 development inputs. `p` is a two-sided exact McNemar test. Intervals are 40,000-resample workload-stratified paired bootstrap percentile intervals for the recovery risk difference (Q minus comparator). These are exploratory development summaries; no multiplicity correction is claimed.

| Threshold | Comparison | Wins / losses / ties | Exact p | Risk difference | 95% paired bootstrap CI |
|---|---|---:|---:|---:|---:|
| 1e-4 | Q vs B | 20 / 0 / 50 | 1.91e-6 | +0.286 | [+0.214, +0.357] |
| 1e-4 | Q vs R | 19 / 0 / 51 | 3.81e-6 | +0.271 | [+0.200, +0.343] |
| 1e-4 | Q vs P | 3 / 14 / 53 | 0.0127 | -0.157 | [-0.229, -0.086] |
| 1e-6 | Q vs B | 23 / 0 / 47 | 2.38e-7 | +0.329 | [+0.271, +0.386] |
| 1e-6 | Q vs R | 21 / 0 / 49 | 9.54e-7 | +0.300 | [+0.229, +0.371] |
| 1e-6 | Q vs P | 4 / 2 / 64 | 0.6875 | +0.029 | [-0.029, +0.086] |
| 1e-12 | Q vs B | 23 / 0 / 47 | 2.38e-7 | +0.329 | [+0.271, +0.386] |
| 1e-12 | Q vs R | 21 / 0 / 49 | 9.54e-7 | +0.300 | [+0.229, +0.371] |
| 1e-12 | Q vs P | 9 / 0 / 61 | 0.00391 | +0.129 | [+0.071, +0.200] |

The lower 1e-4 count than P is a real tradeoff, not a reporting inconsistency: P's signed-unit proposal can support useful approximate equations, while Q only installs a second fit when it meets a 1e-12 training cutoff. Q's advantage is concentrated in exact/near-exact polynomial coefficient recovery. These paired tests share development data with policy design and do not estimate confirmation performance.

### Stage attribution

Joint training/interpolation thresholds across 70 runs:

| Arm / stage | 1e-4 | 1e-12 |
|---|---:|---:|
| B generation zero | 4 | 1 |
| B evolutionary incumbent, before final refinement | 22 | 2 |
| B returned after final refinement | 24 | 7 |
| P generation zero | 5 | 1 |
| P evolution incumbent | 48 | 2 |
| P returned | 55 | 21 |
| Q B evolution incumbent | 22 | 2 |
| Q B result after final refinement, before independent refit | 25 | 7 |
| Q independent refit candidate before Q selection | 61 | 30 |
| Q selected result | 44 | 30 |
| R B evolution incumbent | 22 | 2 |
| R B result after final refinement, before independent refit | 24 | 7 |
| R independent refit candidate before R selection | 10 | 3 |
| R selected result | 25 | 9 |

Q/R refit does not alter the evolutionary trajectory. At 1e-12, B's refinement raises the joint count from 2 to 7, while the independent polynomial fit adds 23 (Q) or 2 (R) to the selected result. At 1e-4, Q's raw fit would meet the joint score in 61 cases, but the strict train-only admission rule returns B on 26 of these; this sacrifices some approximate wins to preserve B's training-selected fallback. P's gain comes mostly from its structurally different initial population plus evolution and final fitting; it is not a clean ablation of coefficient fitting alone.

### Cost and resource accounting

| Arm | Total CPU s | Median / max CPU s | Max loss attempts | Median final-refinement attempts | Max reported proposal/refit work + provider work | Max reported workspace estimate | Initializer `resource_limit` |
|---|---:|---:|---:|---:|---:|---:|---:|
| B | 613.812 | 8.857 / 9.390 | 252,721 | 1,200 | 94,673,938 | Not exported by released provider | 60/70 |
| P | 615.146 | 8.878 / 9.337 | 269,663 | 1,200 | 94,701,864 | 326,320 B | 0/70 |
| Q | 616.717 | 8.889 / 9.523 | 252,722 | 1,200 | 94,720,552 | 326,320 B | 60/70 on released-provider portion |
| R | 616.818 | 8.882 / 9.585 | 250,135 | 1,200 | 94,703,864 | 326,320 B | 60/70 on released-provider portion |

No run exceeded 10 CPU seconds; aggregate measured CPU was 2,462.493 seconds for 280 runs, versus 2,800 seconds of per-arm caps. The max measured combined work stayed below 100M, and loss attempts stayed below 600K. These tables report the driver's conservative workspace estimate for proposal/refit matrices, not allocator-instrumented peak live bytes or RSS; the released provider did not export its estimate. The current assignment did not add allocation instrumentation. Proposal CPU itself was small compared with the search (Q adds about 2.9 aggregate CPU seconds over B), but each arm's total remains close to the fixed search budget.

Q/R's “resource_limit” is the released constructor's status, not a rejection of their independent proposal: in these 3- to 8-variable and five-variable workloads the released provider often falls back, after which the separate fixed-size polynomial proposal still runs under its distinct remaining work allowance. This is recorded rather than hidden.

## Interpretation and limitations

The clearest mechanism is coefficient fitting on a support already proposed by the signed-unit polynomial scaffold. P and Q choose the same signed-unit structures in all 70 pairs, but P leaves their coefficients at signed unit values. Q's Householder fit over exactly those retained constants creates 20 exact real-polynomial identities and 30 strict joint recoveries. R's random support has only four exact identities and nine strict recoveries. This supports systematic quadratic support selection plus coefficient refitting over random support for this suite.

It does not establish that the symbolic-regression engine autonomously discovered the target structures during evolution. Q does supervised, training-only least-squares feature construction after the ordinary search; the method's exact recovery depends on polynomial targets falling inside its fixed degree-two basis and the materialized support fitting grammar/node limits. It leaves cubic, nonlinear, rational and trigonometric tasks to B. The 14-family suite contains many polynomial cases and only five examples per family. No new dataset, held-out model selection, independent confirmation or production default change occurred.

The strict 1e-12 cutoff is an assignment-specific selection guard for this development screen, not a universally appropriate model-order rule. It rejects good approximate improvements that P retains; numerical thresholds are scale-sensitive. Wider-domain assessments overlap the training range, and numerical fit does not prove equivalence. Exact polynomial equality here is stronger, but only applies to the explicitly expanded polynomial expressions under real arithmetic. It says nothing about overflow, domain failure, or identical binary64 evaluation elsewhere.

### Proposed next experiment

Proceed to fresh confirmation with the Q policy frozen exactly as implemented. Use independent dataset seeds and independently generated coefficients, and preserve a separate set of non-polynomial guardrails. Predeclare training-only selection, an exact symbolic polynomial disposition, joint held-out thresholds, per-family recovery, normalized error, complexity and CPU criteria. Keep P as the approximate-accuracy comparator and R as the random-basis control. In particular, report both 1e-4 and 1e-12 outcomes rather than calling Q uniformly superior. Require the exact polynomial gain to repeat and require no material loss on the non-polynomial families before considering production integration. This is a recommendation for a new confirmation only, not an authorization to change production behavior.

## Reproduction

From this branch in a clean checkout, compile the public-API probe with the listed strict-FP Release flags. The matrix input is the preserved development seed file; all output paths below must be fresh because scripts refuse to overwrite:

```sh
set -eu
dir=benchmarks/engineering/polynomial_refit_audit_20261223
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik "$dir/polynomial_refit_probe.cpp" -o /tmp/polynomial_refit_probe
/tmp/polynomial_refit_probe --contract
/tmp/polynomial_refit_probe --fixedcheck
python3 -B "$dir/run_matrix.py" \
  --driver /tmp/polynomial_refit_probe \
  --input "$dir/results/development_10s.tsv" \
  --output /tmp/polynomial_refit_10s.tsv --budget 10
python3 -B "$dir/analyze_results.py" /tmp/polynomial_refit_10s.tsv
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik "$dir/stage_score.cpp" -o /tmp/stage_score
/tmp/stage_score /tmp/polynomial_refit_10s.tsv > /tmp/stage_scores.tsv
```

The independent previous-refit replay procedure is preserved in `PREVIOUS_AUDIT_REPORT.md`; the exact rerun output is `results/jetson_replay_final.tsv`. `results/alignment_jetson.tsv` matches the retained x86-64 alignment diagnostic byte-for-byte (SHA-256 `0dd9075d6cf11fc93c092e9e6aaf6794add0f49ed674a9d16a6062c495f47729`). Primary raw rows, paired recovery table, symbolic dispositions, stage scores, and the analysis transcript are included under `results/`.
