# Frozen prospective plan: retain N and profile one stalled start

Protocol freeze for the ARM64 prospective panel. No scheduled training run has been executed at this revision.

## Pinned source and inputs

- Production/header reference: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- Handoff: `4a6b3e3d1f994c133735a36064ae89c189d8ab79`.
- Profiled-intercept source and synthetic fixture generator: `96f52b6b03299b4dd7035abe90a74f471785b77e`.
- Restricted identity checker and 256-case comparator source: `46551de34d3826f9142d9febd0e41a01f8c483fa`.
- Interval counterexample checker: production-base witness source at `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- Pinned fixture controls and sources remain in Git. `prior_training_hashes.txt` contains the 769 historical training digests used only to reject accidental reuse.
- Prospective `schedule.json` SHA-256: `a12465744f9075d2e33ef9e0eadcc4add0ae1b8f9b3d468bcc343e8ce5fa2b4d`.
- Schedule: 256 fresh IDs, eight families, 32 per family; 24 grid and eight continuous coefficients per family. It balances all six N/S/U arm orders. `draw` is deterministic in `[0,839]`.

The training runner generates each target internally only to produce the fixed synthetic training observations. It passes only the 128 training rows, policy and draw to a worker. It never passes a target string, family name, held-out rows, proof result or assessment score to the fitting worker. Assessment and identity checks start only after the training log has been written.

## Policies

**N** runs the original first eight LM starts and the original conditional ninth start, using the original unprofiled fitter and `reconstructCoefficients()`.

**S** runs N unchanged. If N returns an admitted expression, S returns that same expression and does no extra fit. After a refusal, S checks only the first eight starts. Eligible starts used exactly 128 loss attempts and have finite, nonnegative post-reconstruction relative training residual. If at least 128 loss attempts remain under 1,152, S chooses the smallest residual, breaking exact ties by original slot. It retries the original clipped affine seed in one profiled-intercept LM fit. The N conditional ninth remains unchanged and is completed before this gate.

**U** uses the identical N prefix, refusal/headroom gate, eligible list, start and 128-attempt allowance. It chooses `eligible[draw % eligible_count]`. Since `draw` is uniform over 840 and every possible eligible count divides 840, the mapping has no modulo bias.

Both retry arms preserve all N trial records in order. The extra fit is the final trial. No retry, per-start allowance or candidate is repeated. Every fit is capped at 128 loss attempts; each arm is capped at 1,152 total attempts.

## Fitting and resource limits

- Release: C++20, `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror`.
- Same binary for all arms, one worker at a time.
- Worker: three process-CPU seconds, ten elapsed seconds, 512 MiB address space.
- Scheduled runner: 600 process-tree CPU seconds and 900 elapsed seconds, including all 768 child calls and orchestration. If a call fails, it remains a failure; no retry is permitted.
- Scoring and analysis: separate maximum 180 process-tree CPU seconds and 360 elapsed seconds. The scoring runner stops dispatching with a 60-second CPU and elapsed reserve for analysis/aggregation, plus one worker's own 3-CPU/10-elapsed allowance. The report separates scorer process CPU, scorer child CPU, and analysis CPU/elapsed.
- Record per-call process CPU, elapsed, peak RSS, attempts, all trial lines, route, and profiled-fit counters. Never infer CPU from attempts.
- Existing mathematical-operation and workspace checks in the pinned worker remain enabled. Profile mean/centering arithmetic is separately recorded and charged by the worker.

## Frozen scoring and mathematical checks

After all fit decisions are frozen, independently evaluate each final N/S/U expression and the common N first-eight winner on 128 training, 256 interpolation, 256 outside-box, and 27 boundary observations. The C++ evaluator scores candidate MSE against the generated target observations. A separate C++ pass parses both target and candidate and records bitwise-equal prediction counts plus invalid rows. Binary64 execution equality is not used as a substitute for mathematical proof.

Strict numerical recovery requires finite MSE on all splits and MSE `<= 1e-24` on training, interpolation and outside-box data. Boundary MSE is reported separately. Mathematical identity uses the pinned restricted exact-rational checker. If it does not prove identity, the independent outward-rounded interval checker searches the fixed `[-1.4,1.4]^3` box. A separated interval is a mathematical counterexample; no separation is unresolved. The interval checker never proves identity. Numerical recovery, restricted proof, interval disproof/unresolved and bitwise execution equality stay separate.

Model selection is the worker's existing training-only reconstructed-loss ordering, with its existing deterministic tie behavior. The N-prefix winner is additionally scored after fitting solely to expose whether the original conditional ninth changed an outcome. This diagnostic cannot alter N/S/U selection.

## Frozen analysis and decision rule

For strict recovery and restricted identity, report paired wins/losses/ties by case and by family and grid/continuous class. The exact two-sided McNemar test is used for S versus N and S versus U identity proofs. Their p-values receive Holm adjustment as the two primary inferential comparisons. Report a 10,000-resample paired bootstrap stratified by family and coefficient class (grid/continuous), seed `139900`; it is descriptive and cannot change the criteria.

Apply the published exploratory criteria without treating unlike cohorts as interchangeable:

1. For the historical 241-case replay, report the 192 ordinary stratum separately and verify its recorded no-loss property across all 241. This is an offline reproduction only; its S worker CPU was not measured, so no S/N CPU claim is made for those historical cases.
2. For the fresh 256-case panel, use the same practical threshold on its own genuine nonzero-root-offset subgroup: S has at least four additional strict hits versus N. Report the full 256 and all family/grid strata; do not describe the fresh panel as a 192-case historical cohort.
3. S has a positive net restricted-proof gain versus N.
4. Measured S/N total worker process-CPU ratio is at most 1.15.
5. S and U preserve the complete N prefix and lose no admitted N proof or strict hit. There are no new invalid outputs, attempt-cap violations, reused IDs/training hashes or missing scheduled calls.

U is the matched random control. Results versus U, subgroup results and interval witness dispositions are reported even when the criteria above pass. These thresholds are exploratory, not a basis for a production change.

## Qualification before the scheduled panel

Disposable-only checks use the source fixture's 18 IDs 72000–72017 and a distinct schedule hash. The Release worker contracts, analytic intercept/Jacobian controls, prefix preservation, route selection/ties, refusal/no-retry, short headroom, hash binding and exact score-key checks must pass. ASan/UBSan runs only the native contract suite. No disposable outcome is included in prospective results.

The scheduled fit and score files are append-once outputs. Do not overwrite or rerun them. A failure leaves the panel incomplete and is reported as such.
