# Proposed Jetson test of one conditional profiled fit

## Goal

Determine whether one profiled-intercept fit on an exhausted start can recover additional exact identities after a complete N refusal, while preserving all admitted N results. Test whether ranking by training residual adds value over a uniform retry with the same opportunity. The [archived analysis](README.md) is exploratory. Preserve the earlier failed comparison and its records.

## Preparation

- Follow the Genetik worktree lifecycle. Fetch main and the handoff branch, verify the pinned handoff SHA, and create a clean separate investigation branch based on the fetched production head. Keep all comparison headers fixed at `7f9e845780d1c9442822dccf1d1a2b0dedd38aab` even if main advances. Keep this study independent of PR #146.
- Reproduce the README steps at the exact handoff SHA. The two source commits are `96f52b6b03299b4dd7035abe90a74f471785b77e` and `75a1887baa50634879120dc8383cfa5177c00b47`. Verify all 241 archived choices and the two derived files without rerunning those fits. Run disposable controls and ASan/UBSan on the native contracts. No manual file transfer or privileged operation is needed.
- The supplied scripts implement the C++ worker, controls, offline replay and prospective schedule. Implement the separated training runner, independent scorer and validation for the new three-arm panel. Reuse the published intercept study's code where applicable. Its original two-arm parser assumes at most nine starts. Adapt it explicitly to the new route records, tenth-fit accounting and arm names before starting. Exercise failure, short-budget, ties, refusal, preservation, mismatched training hash and score-binding tests on disposable data.
- Commit the exact worker, runner, scorer, checks, schedule, budgets, endpoints and decision rule before generating scheduled outcomes. Preserve the pre-run revision. No threshold tuning on this panel.

## Fixed prospective inputs

Run `schedule.py` from this handoff. Its JSON digest must be `a12465744f9075d2e33ef9e0eadcc4add0ae1b8f9b3d468bcc343e8ce5fa2b4d`. It specifies 256 IDs, eight families, 32 per family. Each contains 24 grid and eight continuous laws. The schedule balances the six arm orders. All IDs are disjoint from the 769-case guard archive.

Use `fixtures.law(case, family, grid)` and `fixtures.rows(case, target, split)` from the pinned intercept source extracted by `build.sh`. Do not call its old schedule. Use train (128), interpolation (256), outside (256) and boundary (27) unchanged. Check that the IDs are absent from its controls and the training hashes do not overlap previously used inputs. Publish the exact bindings. Repeated law families limit generalization. Keep assessment data and targets out of the training worker. Synthetic training rows and a fixed arm/draw are its only inputs.

## Arms

Build all three from the same Release binary. Follow the per-case arm permutation when calling `worker N (draw % 60)`, `worker S draw` and `worker U draw` with the respective numeric argument and 128 training rows on stdin. The original ninth rule in each uses N's deterministic first eligible pair. Do not pass target information, fit outcomes or assessment data between arms. No full P arm.

1. N completes the first eight starts and its existing conditional ninth.
2. S executes N and always keeps its admitted result. On refusal, if at least 128 attempts remain, consider only the original eight starts that consumed 128 and have finite nonnegative post-reconstruction relative training residual. Profile the original seed of the lowest residual, breaking ties in original slot order. No eligible source means no additional fit.
3. U uses the identical gate and eligible list in original order. Select index `draw % eligible_count` with the supplied draw in [0,839]. The 840-value range supports every eligible count without modulo bias. U matches the additional fit allowance. Actual work may differ.

Hybrid `route` fields are prefix length, prefix attempts and zero-based original start index (-1 for no retry). A retry is always the last trial. Use its `pwork` record to distinguish it from the bias-free ninth. Confirm N prefix equality for every S and U call, including ordinary expression strings, reconstructed scores, attempt counts, stop reasons and the existing ninth when present. Independently validate each arm's selected index and expression. For an admitted N result the expression and counters must remain unchanged. Bind output to ID, input digest, worker hash and arm before scoring.

## Limits

Run one worker at a time. At most 768 scheduled training calls, each once, with 3 CPU seconds, 10 elapsed seconds and 512 MiB address space per Release worker. Use outer limits of 600 process-tree CPU and 900 elapsed seconds for the scheduled training runner including its children. Retain a prospective reserve before dispatch. Record setup and checks separately. Bound post-run scoring and analysis together to 180 process-tree CPU and 360 elapsed seconds. If a run fails, keep the evidence and classify the panel as incomplete. Do not repeat scheduled fits.

Maximum ten fits per hybrid case, nine for N. Enforce 128 loss attempts per fit and 1,152 per arm per case, including rejected trials. Preserve the original reconstruction, validity, memory and per-fit arithmetic checks. Account for extra operations and rows, start counts, attempt totals, fit and reconstruction costs, CPU, elapsed time and RSS. Distinguish any unavailable measurements. Compare total measured worker CPU including screening, reconstruction and retries. Do not infer CPU from attempt counts.

## Frozen decision proposed for this test

The primary outcome is the restricted exact-rational identity proof after reconstruction. Use all 256 paired cases, including refusals as misses. Apply the source algebra and independent interval witness checks. Report unresolved and disproved laws separately. The secondary strict outcome requires finite scores on all four splits and MSE at most 1e-24 on each of training, interpolation and outside. No binary64 identity claims.

Advance to broader validation only if all of these conditions hold.

- S adds at least eight net proofs versus N and at least five versus U. Both paired two-sided exact McNemar tests on proofs must pass Holm correction at familywise 0.05. Report paired wins, losses, ties and stratified paired bootstrap intervals using 10,000 resamples within family and coefficient class, seed 139900.
- No changes to any admitted N result, no lost N proof or strict hit, no newly invalid output and no cap violations. U must meet the same preservation and validity conditions.
- Aggregate S/N process CPU is at most 1.15. Report U/N and S/U, proof gains per CPU-second, and all results separately by family and grid/continuous status. Treat controls and subgroup tests as descriptive.

Publish the sanitized plan, source, per-case outcomes, training and scoring logs, checksums, report and reproduction commands on the new investigation branch. Return its full SHA. Open no PR, merge nothing, change no production defaults and leave prior worktrees and evidence intact.
