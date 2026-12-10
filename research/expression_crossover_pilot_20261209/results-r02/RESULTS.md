# Expression crossover retention pilot: results r02

## Protocol and execution status

This is the result of the frozen six-task, six-seed, two-arm protocol from PR #115, source commit `9f4aab239ede5d9f84f9128a46045bb48785a164`. The source, frozen fixtures, search settings, four decision criteria, seeds, task order, and 45-second per-search CPU and startup-inclusive wall caps were not changed. The dated analysis addendum was frozen before admission: [`ANALYSIS-ADDENDUM-2026-12-10.md`](../ANALYSIS-ADDENDUM-2026-12-10.md), SHA-256 `a55ec21adf6bc4c9e7c5029e1cac16ad550b69c17935d70a21c7cd4ca8028ac3`. It specifies the supplementary equal-task-weighted 10,000-replicate cluster bootstrap using NumPy `Generator(PCG64(202612110))`, `method="linear"`; the pinned NumPy version is 1.26.4.

An initial frozen package, `program-r01`, was never qualified and ran zero invocations: its process ledger has only the creation event and zero charges. The synthetic preflight exposed a stage-binding issue before any target slot ran. I retained that package and ledger as `abandoned-program-r01`; all target searches were run once, only, from corrected `program-r02`. It has its own protocol and ledger.

The r02 bounded gate completed four synthetic qualification invocations, all 72 target searches, and one final campaign-verifier invocation. All target wrapper receipts were terminal; there were no timeouts or unresolved reservations. The bounded campaign-verifier stage failed with exit code 2 because the frozen descriptor expanded its candidate-output fan-in to 72 command-line paths while the adapter parser accepts only one value. The failed receipt is preserved. The bounded campaign scorer and aggregator were not invoked because the verifier output required by those stages was absent. The failed stage was not retried.

For scientific scoring, I invoked the same pinned verifier, scorer, and aggregator functions directly against the saved runner receipts, exports, and frozen data in a separate offline assessment directory. This verified all 72 exports and used the public API evaluator for training and held-out MSE. It did not launch a search or write to the bounded ledger. The bounded stage failure and the supplemental offline results remain separately identifiable in the evidence.

## Search work and gate accounting

All 72 scheduled slots (36 pairs) ran once in frozen order. Underlying search stop reasons were 55 `training_loss_threshold` and 17 `evaluation_budget`; all 72 exports were present and verified offline. No held-out rows were available to any search.

The 3-second gate reservations are separate from the target limits. Search reservations total 3,456 CPU seconds and 3,456 wall seconds: 72 × (45 target seconds + 3 gate seconds). The reserved gate allowance is 216 CPU seconds and 216 wall seconds, leaving 3,240 seconds per resource for the searches themselves. Actual search target CPU was 39.281 seconds and target wall was 53.965 seconds. The gate charged 255.281 CPU seconds and 269.965 wall seconds for target slots, including the 216-second allowances. Actual supervisor CPU was 11.229 seconds and supervisor wall was 9.347 seconds.

| Arm | Candidate evaluations | Crossover calls | Raw proposals | One-sided legal proposals | Target CPU s | Target wall s | Gate charged CPU s | Gate charged wall s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 257,984 | 123,845 | 120,118 | 8,379 | 19.627 | 27.013 | 127.627 | 135.013 |
| Opt-in | 260,416 | 125,023 | 112,839 | 4,737 | 19.654 | 26.952 | 127.654 | 134.952 |

Opt-in used 2,432 more candidate evaluations (+0.94%) and 1,178 more crossover calls, while observing 3,642 fewer one-sided legal proposals. The calls with no proposal were 12,093 baseline and 12,184 opt-in.

| Gate phase | Invocations | Result | Charged CPU s | Charged wall s |
|---|---:|---|---:|---:|
| Synthetic preflight | 4 | Passed | 12.629 | 12.922 |
| Frozen target searches | 72 | All terminal | 255.281 | 269.965 |
| Campaign verifier | 1 | Failed nonzero exit; receipt retained | 3.108 | 3.177 |
| Campaign scorer | 0 | Not run; verified-receipt output absent | 0 | 0 |
| Campaign aggregator | 0 | Not run; scorer output absent | 0 | 0 |
| **Total** | **77 of 79** | **No pending reservation** | **271.017** | **286.064** |

The supplementary offline verification, scoring, and aggregation used 2.464 process CPU seconds plus 1.293 evaluator-child CPU seconds (3.757 CPU seconds combined) and 3.340 wall seconds. Those costs are outside the bounded gate charges. The final r02 process ledger head is `7d9bd65f8d11b495388b5cd567deae4096675cfaf9044dc122e0e65aca3138d0`; its event count is 156, invocation count is 77, and `pending` is null. The 79-invocation cap retains two unconsumed assessment slots; no further target run is authorized or proposed.

## Mechanistic proposal outcomes

The denominator for the one-sided rate is every raw proposal after the crossover-rate draw. Baseline had 8,379 / 120,118 = 6.976% one-sided proposals across 123,845 crossover calls. Opt-in had 4,737 / 112,839 = 4.198% across 125,023 calls; all six tasks had at least one such event.

In opt-in, all 4,737 one-sided legal children were inserted and scored. Four strictly beat the best valid score from their parent generation. Thus:

- Improvements / all opt-in one-sided legal proposals: **4 / 4,737 = 0.0844%**.
- Improvements / opt-in one-sided events whose retained child was scored: **4 / 4,737 = 0.0844%**.

The frozen mutation counters report 42,335 left-direction and 42,579 right-direction candidates changed by mutation across the opt-in arm. They do not retain the event-level intersection between mutation change and the four credited improvements, so the changed-versus-unchanged split of credited improvements is **unavailable**; no split is inferred.

## Held-out results

Each arm's equation was selected from training information and frozen before scoring. The threshold for numerical recovery is NRMSE `<= 1e-6`, with the frozen normalization `sqrt(held-out MSE) / max(1, training-target RMS)`. All 36 pairs have two finite scores. Per-seed scores, signed paired changes (opt-in minus baseline), recovery changes, and equations are in [`HELDOUT-PAIRS.csv`](HELDOUT-PAIRS.csv); raw scores are in `offline-assessment/heldout-scores.json`.

| Task | Complete pairs | Baseline recoveries | Opt-in recoveries | Mean paired NRMSE change | Improved / worse pairs | Median baseline / opt-in NRMSE |
|---|---:|---:|---:|---:|---:|---:|
| t01 | 6/6 | 6 | 6 | 0.000000 | 0 / 0 | 0 / 0 |
| t02 | 6/6 | 6 | 6 | 0.000000 | 0 / 0 | 0 / 0 |
| t03 | 6/6 | 6 | 5 | +0.125831 | 0 / 2 | 0 / 0 |
| t04 | 6/6 | 1 | 2 | -0.004061 | 1 / 2 | 0.699131 / 0.699131 |
| t05 | 6/6 | 3 | 3 | -0.032883 | 2 / 3 | 0.341452 / 0.242869 |
| t06 | 6/6 | 5 | 6 | -0.125261 | 2 / 2 | 7.36e-17 / 3.68e-17 |
| **Total** | **36/36** | **27** | **28** | — | **5 / 9** | — |

There were 22 tied pairs, three recovery gains, and two recovery losses. No task crossed the frozen 10% median-NRMSE regression limit. The supplementary task-cluster bootstrap equal-task-weighted point estimate is `-0.00606248`; its 95% interval is `[-0.06398440, 0.05743494]`. The interval is available because all 36 scheduled pairs have two finite scores; it includes zero. It is supplementary and does not replace the four written criteria.

## Primary metric and decision

The primary metric is paired change in best training MSE at matched candidate-evaluation count. The saved discovery-generation and candidate-evaluation records support 17 of 36 pairs at a matched count; 19 are unavailable because at least one selected winner was discovered after the common evaluation count. The 17 supported paired changes average `-0.258564` MSE (negative favors opt-in); task-level means and each status are in [`PRIMARY-METRIC.csv`](PRIMARY-METRIC.csv). By task, supported pair counts and mean changes were t01 5 / 0, t02 2 / 0, t03 2 / +0.799102, t04 4 / -0.001031, t05 3 / -1.199372, and t06 1 / -2.391550. These available pairs are selected by discovery timing, so the headline comparison remains the frozen held-out paired analysis.

| Frozen criterion | Result | Evidence |
|---|---|---|
| 1. At least 5% one-sided proposals and at least four tasks with an event | **Fail** | 4.198%; events in 6/6 tasks |
| 2. At least 60% of scored one-sided retained children beat the parent-generation best | **Fail** | 4/4,737 = 0.0844% |
| 3. At least 22 held-out improvements, at most 8 regressions, at least 3 recovery gains, and no more recovery losses than gains | **Fail** | 5 improvements, 9 regressions, 3 gains, 2 losses |
| 4. No task median regression over 10%, and median CPU increase at most 10% | **Pass** | No task regression; median opt-in CPU change -0.62% |

**Recommendation:** keep the all-or-nothing behavior as the production default and do not promote single-legal-child retention. The mechanism was uncommon, and credited parent-best improvements were rare among scored one-sided children. The held-out screen did not meet the frozen improvement/regression requirements. Any follow-up should first add event-level mutation-to-improvement attribution and fix the bounded verifier's multi-export argument handling, then receive separate review and authorization. No production default changed.

## Evidence pointers

- `program/` contains the exact frozen r02 package bytes, all 77 gate run receipts and outputs, input manifests/bundles, and terminal candidate exports.
- `ledger/` contains copied final process budget state and the append-only event chain.
- `offline-assessment/` contains public-API-verified export records, held-out scores, and the complete generated analysis JSON.
- `EVIDENCE.SHA256` covers every file beneath this result directory, including the failed verifier receipt. The source fixture and qualification manifests remain in the sibling `source-frozen/` and `fixtures/` directories.
