# Time-matched rational-initializer search study

Base: `f33e9dcf30d9963dab723be90b58348124df8f65` (merged main after PR #101). Production code and defaults were unchanged.

## Question and design

This compares ordinary Genetik search against the same public `symbolicRegression` API with its training-only rational initializer enabled. Each launch had one CPU core, the same Release binary and search/fitter settings, and a 120-second outer wall limit from launch. A stop request was issued at launch+100 seconds; the output was serialized before the outer deadline. Initializer work was inside that same elapsed allowance. Candidate-evaluation and training-loss limits were set far above observed use so the timed stop governed every run.

Task A ([-1,1]): `(0.71 - 0.23*x + 0.11*x^2)/(1.35 + 0.17*x + 0.08*x^2)`.
Task B ([-1,1]): `(0.39 + 0.22*x)/(1.45 + 0.13*x^2) + 0.37*sin(1.45*x)`.

There were four paired seeds per task. The 31-row training grid was `x_i=-1+2i/30`; the disjoint 32-row held-out grid was `x_j=-1+2(j+0.5)/32`. Search and initialization read training rows only. A bounded freeze stage saved each offered initializer and final winner before held-out assessment. The assessor recomputed predictions from those frozen equations and reported original source-level divisor validity over closed `[-1,1]`.

## Synthetic timing qualification

The common `-O3 -DNDEBUG` adapter used the public API and a 100-second launch-clock cancellation request. The final synthetic bounded package showed ordinary search completed 37,531 candidate evaluations and seeded search 49,770; both exported equations at the planned stop. Seeded search admitted the offered model; its fitter ended at `ResourceLimit` after 3,689 work units. Independent scoring reproduced all 31 public training predictions in each arm with zero mismatches.

Three earlier frozen synthetic attempts exposed preparation issues and were retained: the initial configuration ended at a 20-generation ceiling after 504 candidates; three later single-arm attempts reached the default 3-second supervisor CPU cap, because the 8-second allowance had not been set on each run entry. The passing package sets the existing per-run supervisor allowance to 8 seconds. These were synthetic-only; no target search ran before target freeze.

## Primary results

| Task | Ordinary recovery | Seeded recovery | Seeded wins / ties / losses vs ordinary | Seed admitted | Seeded winner improves offered seed |
|---|---:|---:|---:|---:|---:|
| A | 3/4 | 4/4 | 4/0/0 | 4/4 | 4/4 |
| B | 4/4 | 4/4 | 2/0/2 | 4/4 | 4/4 |

The initializer enabled 8/8 admissions and used 3,689 initializer work units per seeded run; its status was `ResourceLimit` with detail `design operation allowance`. Ordinary runs made no initializer call and used zero initializer work. All 16 searches completed with an equation and the planned `cancelled` stop reason. There were no missing runs, missing equations, or incomplete pairs.

**Equal-time comparison:** seeded search had lower held-out error in 6/8 pairs (all four A pairs, two B pairs), no ties, and higher error in the other two B pairs. The two arms received the same 100-second search window from launch, including initialization in the seeded arm; candidate counts and fitting work were outcomes rather than equalized quotas.

**Improvement over offered seed:** the final seeded winner improved held-out error in all 8/8 runs, including all four mixed-task runs. In A, the offered seed NRMSE was `0.0003989624056872971`; in B, the training-only rational initializer returned a polynomial divided by 1, with NRMSE `0.027270834952977996`. All eight final seeded winners were more accurate than their offered initializer.

Across all runs, ordinary search recovered 7/8 and seeded search recovered 8/8 at the frozen `1e-6` threshold. Task A ordinary was 3/4 and seeded 4/4; task B both arms were 4/4.

## Per-pair errors and equations

The exact per-run equations, offered seeds, normalized scores, original-divisor classifications, candidate counts, fitting counters, CPU, and elapsed time are in [SCORECARD.md](SCORECARD.md) and [scorecard.csv](scorecard.csv). Paired score arithmetic is independently recomputed in [assessment.json](assessment.json); every pair label matches the frozen bounded aggregator.

## Domain validity

Every offered seed was `valid_proven` on `[-1,1]`. Fifteen final winners were `valid_proven`; Task A seeded seed 202612504 was `uncertain` under the conservative interval assessor. No model was classified sampled-invalid. Domain classification concerns source divisors in the returned equations and is separate from held-out numerical accuracy.

## Work, elapsed time, and accounting

All 16 target runs stopped by the planned cancellation at approximately 100.0 seconds of child elapsed time; bounded receipt elapsed time was about 100.3 seconds including launch/supervision. Target process CPU ranged by run and is recorded per row; the target bounded package charged 1,382.383 CPU seconds and 1,670.516 wall seconds across 22 invocations, including winner freeze, assessment, aggregation and verification. Every target search receipt reports completed status and was within the 117-second worker ceiling plus 3-second supervisor outer allowance.

The passing two-run synthetic package charged 168.029 CPU and 206.370 wall seconds. Preserved failed synthetic attempts charged 363.164 CPU and approximately 363.363 wall seconds. The final Release build was measured at 39.26 CPU seconds and 40.29 wall seconds; one superseded Release build was measured at 39.15/40.38 CPU/wall seconds. The first compilation measurement is unavailable and remains unknown. The frozen prospective cumulative CPU and wall ceiling was 3,200 seconds; the target-program sub-ceiling was 2,300 seconds.

## Conclusions

At equal end-to-end time, the rational-seeded arm beat ordinary search in 6/8 pairs, with a clear 4/4 advantage on the pole-free rational task and a 2/4 split on the mixed task. Independently, longer seeded search improved on its own offered seed in every run, including all mixed-task seeds. These findings do not establish that seeding is uniformly better than ordinary search on the mixed family: the pairwise comparison was two wins and two losses there. Production defaults remain unchanged.
