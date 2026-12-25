# Proposed Jetson comparison of guarded refits with conditional reserves

Proceed only on Karl's new prospective approval. Fetch all inputs directly from GitHub using [REPRODUCE.md](REPRODUCE.md). Keep this reference and earlier results unchanged. Work in a new isolated investigation branch from current origin/main. This is a synthetic engineering comparison. No competitive campaign, production changes, services, PR or merge.

## Preparation

Reproduce the adjacent audit, native contracts, compiled ID checks, schedule, and four-trace parity test. Verify the reference hashes, generated source changes and the toolchain. Require same-toolchain slot parity for the original and augmented lists. Compare to the archived Jetson lists separately, investigate discrepancies and retain them. Do not mix the old 72 IDs with fresh results.

Use the supplied C++ stages, decision.py and schedule.tsv. Implement a small bounded runner and independent scorer using the pinned G and V scripts as examples. Test parsing, absence, failed child handling, accounting and score binding on archived or artificial records. Commit a local plan and the executable harness before fresh execution. Log source and executable hashes, compiler flags and CPU model. Keep fresh data out of development. No outcome-based changes, replacements or tuning.

## Fixed design

The schedule contains 96 new exponential-product datasets and 24 log/radical guardrails. The primary family has the larger sample because every previous net improvement was there. Each family balances the three input sampling modes and the six execution orders. Check no overlap with prior schedules before running. Retain the same training, interpolation, wider split and generating-law definitions as G. Use G's pinned evolution settings. This measures a postprocessor on traces.

For each scheduled ID run the trace driver once using the workload column, arm A, budget argument 6, seed, and trace mode as in G. Require the correct seed, 20 generations and 46 recorded proposals per generation. Run three screens serially in scheduled order. All take family, seed, the identical trace path and a unique output directory.

- D runs B/original. Use its full/pair-slots-SEED.tsv as the guarded reference.
- P runs B/shared/product. The original view must match D's full slots byte-for-byte. The full view contains ordinary and product terms.
- R runs B/shared/random. Apply the same original-view check. The random wrappers can include multiplication. Record actual overlaps, distinct terms, projections and unique pair solves.

For both shared screens verify 20 rows of shared-work.tsv, exactly n*(n-1)/2 projections per generation and at most 16 distinct pair trials. For each view check all 160 slot keys and statuses. Freeze the lists before fitting. A timing advantage from sharing calls between arms must never enter a comparison.

Use the pinned guard executable from B/fresh with absolute paths and separate working directories. Follow V's seed-list and cap-file formats. Invoke guard with slots, seed file, cap file and fixed-primary. Read only the fixed SdivScale result for selection. Ignore the diagnostic A row. Use at most two starts per invocation, 128 loss attempts per start, gradient tolerance 1e-14 and original step tolerance. Preserve actual histories and invalid-start or invalid-fit diagnostics.

Fit D once. Its starts have priority and must never be replaced in the fitting queue. If decision.reserve_needed(D_training_mse) is false, both conditional policies return D unchanged and neither incurs reserve fits. Otherwise run the two augmented lists through guard once each, in their scheduled relative order. Apply decision.select independently to D and each of P and R. Each policy has at most two extra starts, even if a start repeats D. Record repeats and charge all work. This tests the augmented ranking, without requiring the chosen pair to use a supplement. Use None only for a documented empty valid pool. Execution failures and missing outputs are failures, never empty pools.

The selector receives training MSE only. Driver stdout includes secondary scores. Isolate those fields from selection and freeze the chosen arm and expression before independent scoring. Recheck all winners through the native --score path and domain_batch, bound to the exact seed and expression. Evaluate original family-specific negative controls including the unshifted affine control. Apply the pinned interval checker inside [0.02,2.5]^2 and [-1.44,1.44]^3. Record unqualified low-error cases and all witness dispositions. No conclusion of exact identity from small error or absence of a witness.

## Prospective bounds and decision

Suggested maximum of 1,200 local CPU seconds and 1,800 elapsed seconds for numerical work, including archive replay, slot checks, validation, failed attempts, scoring and analysis. Source preparation and compilation are separate. Meter supervisor and child CPU without double counting. Keep a margin for finalization and stop before exhaustion. At most 120 new datasets, 120 fresh traces, 360 fresh screen invocations, 120 guarded baseline fit calls and 240 conditional reserve fit calls. No fresh retries. Use ordinary unprivileged CLI execution. No new infrastructure.

For D count the shared trace, original screen and D fit. For each conditional policy count the trace, its own complete dual screen, D fit and any reserve fit. Charge selection and orchestration costs consistently and report physical execution totals separately. Preserve the six-second per-policy per-ID CPU qualification rule. Treat missing, invalid and over-budget results as misses. Report timings and results both before and after the ceiling. Do not substitute any arm.

Primary outcome is a boundary-valid winner with training, interpolation and wider MSE each at most 1e-24 within budget. Compare conditional P with conditional R and with D on the 96 exponential datasets. Use paired two-sided exact sign tests, Holm adjustment over those two comparisons and paired 95% intervals. Report both families separately, all disagreements, 1e-12 guardrails, complexity, trigger rates, reserves by winning fit index, training and held-out MSEs, invalid outputs, CPU and peak RSS. Count log/radical outcomes separately from the primary tests.

Proposed advancement criteria require complete coverage and valid accounting, no per-arm ceiling violation, no new boundary-invalid winners, preservation of every D qualified 1e-12 hit and no loss in log/radical qualified 1e-24 count. Require at least eight net additional primary hits versus D and a positive net gain versus R, with both adjusted p-values below 0.05. Require aggregate charged CPU for conditional P no more than 1.15 times D. If inconclusive or negative, preserve that conclusion. Passing supports a public-API experiment only.

Publish sanitized sources, per-ID evidence, failure records, checksums, analysis, limitations and reproduction commands on a new results branch. Return its SHA, the measured answer and a recommendation. Leave defaults and existing worktrees untouched.
