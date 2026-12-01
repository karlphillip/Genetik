# Retrospective fixed-topology fit diagnostic: A / seed 96103

## Scope and freeze

This diagnostic used the generation-zero pre-fit tree preserved in #87 for task A, seed 96103. It made exactly two target fit calls from that same parsed tree: ordinary serial LM, then always-rank-aware LM. Fallback was disabled in both. Each arm created a fresh `TrainingObjective` with a 170-unit shared-work cap. The existing 15 training rows and coefficient bounds `[-8,8]` were used. The original LM limits remained 64 objective evaluations, 64 Jacobians, 64 iterations, and 1,000,000 mathematical operations. Selector derivative evaluations were charged to the rank-aware arm's shared allowance.

The task base is merged `origin/main` SHA `d441710bbf875c6f54da38c33bdfe2d30836cbbb`, which contains #87 merge `d441710bbf875c6f54da38c33bdfe2d30836cbbb`. The target plan was frozen as bounded-program protocol SHA-256 `98b487b8f2f232e53d818f62ab56fade40b68f51023f2f50ef03e43d7c32f2b6`. It pins the saved tree SHA-256 `9a6ff648d0a9657afe6271be9dbe3e6ae1f73cf2768f7d939f069eb3ef9b30cf`, original training CSV SHA-256 `77ac17cad969dae017802e905e6a8fc50ad8f537797f0aff0b6eea7dd765c158`, source and executable hashes, run order, fitting limits, and both target configurations. The fit runner received only that expression and training rows. The retrospective witness coefficients were not included in its configuration, initialization, or selection.

The post-fit exact/domain assessor source SHA-256 is `2f2588b460efe21e32720f178d9fe2ac67f4c3db7dbc237fab1800a35cc90093`. It ran only after both returned fit blobs were frozen; its result and source hash are retained in `outputs/offline-assessment.json` and `source/offline_assess.py`.

Before either target call, the actual C++ adapter and bounded runner were rehearsed on a distinct synthetic affine tree and synthetic training rows. Both modes completed with fallback disabled and recovered the synthetic affine model to training MSE `1.2116370567776758e-22`. The first draft rehearsal had a malformed JSON delimiter and stopped with a nonzero synthetic receipt before any target fit. That package and receipt remain preserved under `preparation-failure/` and `frozen-program/`; the adapter output was corrected, rebuilt, and rehearsed successfully in the separate v2 package. No target fit was issued under the failed draft package.

## Paired fit results

Metric: held-out RMSE divided by `max(1, training-target RMS)`, threshold `<=1e-6`. The training-target RMS is `0.9347316341524823`, so the denominator is 1. Both returned models are defined throughout closed `[-1,1]`, but neither is exactly equivalent to the target or meets numerical recovery. The returned equations and models were frozen in package stdout files before the scoring phase opened the held-out CSV.

| Arm | Native LM stop → public fit stop | Training MSE start → final | Adjustable literal node indices | Returned coefficients by occurrence `a…g` | Shared work / work detail | Held-out normalized RMSE | Recovered | Whole domain | Exact identity | Target-stage CPU / wall s; full process-tree CPU s |
|---|---|---:|---|---|---|---:|---|---|---|---:|
| Ordinary LM | `singular_system` → `minimum_step` | 0.6714375814477503 → 0.6714375814477503 | `[1,4,5,7,12,13,17]` (all seven LM parameters) | `[-3.3845445049335865, 5.88956057717111, -0.45162516315438506, 7.2971384348420685, 3.2217791763157138, -6.568757152584792, 3.9645280381674475]` | 1/170 units; 1 loss attempt, 1 objective, 1 Jacobian, 1 iteration; 1,710 mathematical operations | 0.8055362454400131 | no | valid | no | 0.091880 / 0.165355; ≥0.242834 |
| Always-rank-aware LM | `evaluation_limit` → `evaluation_limit` | 0.6714375814477503 → 2.1258008168631318e-05 | `[1,5,12,17]` (occurrences `a,c,e,g`) | `[-0.46104050930310086, 5.88956057717111, -1.1449460950190067, 7.2971384348420685, 1.7101241570645718, -6.568757152584792, 2.6992236960807174]` | 170/170 units; 105 selector derivative evaluations + 65 LM loss attempts (64 LM objective evaluations); 27 Jacobians, 27 iterations; 7,517 selector and 39,045 LM mathematical operations | 0.004814484299821334 | no | valid | no | 0.090537 / 0.159488; ≥0.238611 |

The target-stage CPU/wall columns are the harness-measured stage process CPU and elapsed wall from the frozen receipts; the elapsed wall includes waiting for the adapter subprocess. `Full process-tree CPU` is the receipt's worker-process-tree measurement and is a lower bound that includes descendants. The full invocation wall (including supervisor) was 0.301224 s for ordinary LM and 0.275293 s for rank-aware LM. CPU is not split into a standalone C++-only measurement. Both target processes returned status `completed`; neither timed out. The original seven starting literals were preserved in both arm outputs.

The ordinary LM native solver reported `singular_system` on its first baseline evaluation. The public fit API maps that nonzero-residual singular stop to `minimum_step`; the expression and training MSE remained unchanged. The rank-aware selector kept literal node 17 (`g`) adjustable. Its accepted `g` stayed positive, changing from `3.9645280381674475` to `2.6992236960807174`; the sign did not change. Rank-aware LM improved training MSE substantially but exhausted its shared allowance at the evaluation limit.

## Selected-coordinate algebra

The fit miss does not arise because the selected coordinates make the target unrepresentable. Offline exact algebra verified an in-bounds witness for each arm while holding any unselected rank-aware literals at their exact starting binary64 values.

For ordinary LM all seven coordinates were adjustable; the known witness is `a=3−2√3, b=3+2√3, c=d=e=1, f=−4, g=−1`. It proves exact identity with `(3−2x)/(4+x)` and keeps the original divisor positive on `[-1,1]`.

For rank-aware LM, `a,c,e,g` were selected and `b,d,f` stayed fixed at their starting values. The exact coefficient equations reduce to `b*c*d = 3+2√3`, `e*f = −4`, `g = −1`, and `a = 3−2√3` (the conjugate root is also valid). These selected values satisfy `[-8,8]`; the preserved source divisor becomes `4+x`, which is positive on the full interval. Thus the selected subset can represent the target even though the accepted rank-aware result kept `g>0` and missed recovery.

This is a retrospective representability certificate, not evidence that LM visited the witness or that a particular solver component caused the miss. Ordinary fitting stopped on its singular baseline; rank-aware fitting made progress and used all shared work, but did not reach an equivalent coefficient set. The exact trajectory-level reason the rank-aware fit stopped short remains unresolved without further fitting instrumentation or a separately authorized experiment.

## Verification and recommendation

The corrected bounded package completed its synthetic rehearsal, two target fit calls, post-fit verification, held-out scoring, aggregation, and recovery verification. `research_execution.py verify-program` reports `valid` for all 7 frozen invocations; the complete hash-chained process ledger, receipts, and outputs are preserved under `v2/`.

Recommendation: keep ordinary LM as the production default. This fixed-tree comparison shows a clear singular-start limitation for ordinary LM and a useful rank-aware improvement under equal shared work, but neither arm recovered the target and the rank-aware result remained about `4.8e-3` normalized held-out RMSE. The data support a further controlled fitting study, not a production-default change. Production behavior was not changed.
