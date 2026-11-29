# Prospective rank-aware LM fallback benchmark

## Status

The target comparison did not pass bounded-program preflight. **Zero of the 28 authorized target searches ran; zero target equations were frozen or scored.** The benchmark is therefore unavailable, not a miss for either method. No target training file was passed to Genetik. The protocol, failed admission receipt, ledger state, and synthetic rehearsal are retained under this directory.

The task worktree started from fetched `origin/main` at `1922403b98da8c40c2b95dc67452d9c656601ebd`, containing the PR #79 merge. The immutable bounded-program identity is SHA256 `aadd21e843d6a9c5364c4fa41a9c9e1d9653257502a9dfaa374ddff102de1d97`.

## Historical study disclosure

The closed PR #79 study remains unchanged. Its v3 record reports one pre-admission, training-only search for seed 91001. It had no held-out score and was not an admitted run. This is disclosed separately and is not counted among the new 28 searches.

## Frozen prospective design

Targets and settings were fixed in `predeclared-order.json` before any target invocation:

- Affine: `y=1.5*x-0.75`; quadratic: `y=0.5*x^2+1.25*x-0.75`.
- Training inputs `{-2,-1,0,1,2}`; held-out inputs `k/8` for odd `k=-15..15` (16 inputs). Recovery threshold: held-out MSE `<=1e-12`.
- Seven paired seeds, 92001–92007, per task. The first arm alternates by seed within each task.
- Add/Multiply grammar, initial and mutation depth 2, 50 candidate evaluations, LM coefficient bounds `[-8,8]`, 512 loss attempts, 64 iterations, 128 objective and Jacobian evaluations, one million LM arithmetic operations, rank tolerance `1e-10`.
- Identical per-invocation caps: 120 CPU seconds, 120 wall seconds, 512 MiB address space, 8 MiB output. The effective coordinator address-space ceiling was 512 MiB; this cap was checked before the frozen plan.
- Complete bounded phase plan: 4 synthetic preflight stages, 28 target runner stages, 1 verifier, 1 scorer, and 1 aggregator (35 invocations). The aggregate reservation is 4,305 CPU and wall seconds including the supervisor allowance of 3 seconds per invocation. The persistent ledger was initialized only for this package; the earlier seed-91001 event remains separate historical evidence.

Target runner manifests contain only the training artifact and run binding. The held-out paths appear only in the scoring manifest. Search and score output schemas report total training-loss attempts, LM objective evaluations, selector evaluations, LM arithmetic, and in-process CPU/wall time separately.

## Synthetic command rehearsal

The final pinned executable and the prospective v4 adapter were exercised on disposable synthetic `y=x` inputs using the actual runner, verifier, scorer, and paired aggregator command lines. Both arms returned `x0`, with synthetic held-out MSE 0. The paired outcome was 0 gains, 1 tie, and 0 losses. Rank-aware fallback ran once and improved the candidate fit, but the final selected winner did not change. The rehearsal rejected swapped arm labels, duplicate candidates, and a missing arm, and marked an incomplete pair explicitly. See `synthetic-rehearsal-final/`.

This direct CLI rehearsal passed. The separate outer bounded-program invocation then failed before it could execute the runner stage.

## Admission failure and accounting

Frozen run `preflight-runner` was reserved once. The bounded supervisor returned `launch_error` with:

`FileNotFoundError: .../out/frozen/rank-aware-lm-fallback-prospective-20261128/runs/preflight-runner`

The coordinator created `runs/preflight-runner` and wrote its reservation. The isolated worker then started in its temporary directory and attempted to resolve the runner's relative child working directory there. That relative path did not exist from the worker's current directory, so launch failed before the stage process or Genetik executable started (`returncode=null`, target CPU and wall work 0, no candidate output). This was a caller-to-worker working-directory handoff defect, not a failure to create the reserved run directory.

The receipt measured 0.109267 CPU seconds and 0.149367 wall seconds for the supervisor invocation (the receipt's target child wall time was 0.012764 seconds). These are measured times. The ledger separately charged the full 123 CPU seconds and 123 wall seconds for the per-invocation envelope because process-group RSS was unavailable. The canonical ledger records one reservation and qualification status `preflight_pending`. The failed stage cannot be retried under this frozen protocol. No campaign invocation was reserved.

Consequently, all per-seed equations, errors, recovery decisions, fallback counts, pair outcomes, and target computational-work differences are unavailable. The frozen package itself is retained for diagnosis; it is not a qualified comparison.

## Recommendation

These target results do not support recommending rank-aware fallback for autonomous scalar search. The synthetic check confirms its expected candidate-level behavior on one fixture, while the selected winner remained unchanged. Production remains ordinary LM with the fallback opt-in. A new run would require a separately authorized and reviewed execution protocol; no continuation or replacement campaign was started here.
