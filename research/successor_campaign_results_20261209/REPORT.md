# Genetik successor campaign results: I.13.12 and I.12.11

## Execution and admission

The successor campaign was admitted on `skynet-jr` by the merged bounded gate at `ecdccfd8ea0cfa857e9278c959d7cfac4427bfd3` (PR #113 merge). The admission accepted proposal SHA-256 `63b106368a71ee37ec80bca090f8e9f3e621e8d29a69a4b1c5dc6325d38e1653`, predecessor protocol SHA-256 `818773a460b83fce57baea8efd856b517dcd6b474957a3ede5e2dd0dc23d2517`, predecessor event-chain head `b48463e4850eae338ab4633ffcf667785a3bdab7c882d51d37529bed520b4fd4`, and the seven bound predecessor receipts with their existing charges. The gate returned admission protocol SHA-256 `8b58a85640f382a8d81d926ff84d3ef94a551367b830bdf3d628ddc412bf2246`.

The frozen search order and seeds were preserved: I.13.12 seeds 202612061, 202612062, 202612063, then I.12.11 with the same seeds. The reference laws are `x4*x0*x1*(1/x3 - 1/x2)` and `x0*(x1 + x2*x3*sin(x4))`, respectively. Search received the frozen 512 training rows only; held-out scoring used the same 2,048 disjoint rows per task after all six exports were frozen. Their hashes were frozen in `evidence/successor-r01/outputs/candidate-exports.frozen.sha256`; only then did the campaign verifier, scorer, and aggregator run. No snapshot leader was substituted for a candidate export.

All six runner receipts have status `completed` and return code 0; each search stopped at its configured internal graceful stop (`search_stop: cancelled`). All six candidate exports exist and passed the campaign verifier. Each receipt charged about 113.2–113.3 wall seconds, within the 120-second startup-inclusive slot allowance.

## Six-slot scorecard

| Task | Seed | Runner outcome | Export | Nodes | Held-out normalized RMSE | Whole-law equivalence on domain | Source-divisor validity | Trace components |
|---|---:|---|---|---:|---:|---|---|---|
| I.13.12 | 202612061 | completed; graceful stop | yes | 20 | 0.405518342 | disproved | uncertain | prefactor_x4_x0_x1, reciprocal_x2, reciprocal_x3 |
| I.13.12 | 202612062 | completed; graceful stop | yes | 23 | 0.506082722 | disproved | valid | reciprocal_x2, reciprocal_x3 |
| I.13.12 | 202612063 | completed; graceful stop | yes | 25 | 0.357621653 | disproved | uncertain | reciprocal_x2, reciprocal_x3 |
| I.12.11 | 202612061 | completed; graceful stop | yes | 24 | 0.244513162 | disproved | valid | outer_x0, sin_x4, x1 |
| I.12.11 | 202612062 | completed; graceful stop | yes | 24 | 0.279915184 | disproved | valid | outer_x0, product_x2_x3_sin_x4, sin_x4, x1 |
| I.12.11 | 202612063 | completed; graceful stop | yes | 25 | 0.156257495 | disproved | valid | outer_x0, product_x2_x3_sin_x4, sin_x4, x1 |

**Outcome: 6/6 exports verified; 0/6 numerical recoveries.** Numerical recovery uses the frozen held-out normalized-RMSE threshold `1e-6`; the lost-candidate screen uses its separately frozen training threshold `1e-3`. The source-divisor interval checker certifies four selected equations as valid and returns uncertain for I.13.12 seeds 202612061 and 202612063. Those uncertainty results are retained explicitly; neither is promoted to valid. The complete-law saved-observation scan and its unresolved comparisons are detailed below.

## Frozen lost-candidate screen

Each before-fit trace equation, after-fit trace equation, snapshot candidate, and snapshot leader is a separate observation. Repeated expressions remain repeated observations. Training NRMSE uses the frozen scorer denominator `max(1, sqrt(mean(training_y^2)))`; the threshold is `1e-3`. The independent cross-check aggregate is reproduced exactly: **115,051 finite observations and zero numerical hits at `1e-3`**. There were 115,117 observations total, 66 missing/nonfinite scores, and zero observations qualifying by either numerical threshold or verified whole-law match.

| Task | Seed | Trace before | Trace after | Snapshot candidates | Snapshot leaders | Finite | Missing/nonfinite | Minimum training NRMSE | At `1e-3` | Repeated equation observations | Exact repeated source/score records |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| I.13.12 | 202612061 | 7684 | 7684 | 7680 | 60 | 23093 | 15 | 0.418597 | 0 | 12997 | 2454 |
| I.13.12 | 202612062 | 5356 | 5356 | 5248 | 41 | 15995 | 6 | 0.519074 | 0 | 8573 | 1450 |
| I.13.12 | 202612063 | 5701 | 5701 | 5632 | 44 | 17063 | 15 | 0.351639 | 0 | 9188 | 1612 |
| I.12.11 | 202612061 | 6739 | 6739 | 6656 | 52 | 20177 | 9 | 0.246840 | 0 | 11385 | 2482 |
| I.12.11 | 202612062 | 6151 | 6151 | 6144 | 48 | 18485 | 9 | 0.263604 | 0 | 10297 | 1912 |
| I.12.11 | 202612063 | 6771 | 6771 | 6656 | 52 | 20238 | 12 | 0.156276 | 0 | 11408 | 2263 |
| **Total** |  | 38,402 | 38,402 | 38,016 | 297 | 115,051 | 66 | — | 0 | 63,848 | 12,173 |

Repeated equation observations equal equation-bearing observations minus unique equation strings within the seed. Exact repeated source/score records require the same source category, equation, and training MSE. All instances were included in score, missing-value, and threshold counts; deduplication was used only to avoid repeating the same symbolic comparison.

## Complete target-law scan of saved expressions and subtrees

Both frozen laws were compared with every distinct saved equation and every source subtree in before/after-fit traces, generation snapshot candidates, and snapshot leaders. A subtree was skipped only if one or more required variables `x0`–`x4` were absent. Possible comparisons used exact symbolic simplification; a nonzero in-domain high-precision witness records a disproof. Every exact symbolic match is checked against the original source divisions on `[1,5]^5` before acceptance. No verified whole-law expression or subtree was found. Unresolved comparisons remain unknown rather than being counted as disproved.

| Task | Seed | Unique equations | Missing required input | Direct counterexamples | Direct unresolved | Possible subtrees | Subtree counterexamples | Subtree unresolved | Valid whole-law matches | Selected winner divisor check |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| I.13.12 | 202612061 | 10111 | 9371 | 738 | 2 | 579 | 578 | 1 | 0 | uncertain |
| I.13.12 | 202612062 | 7428 | 7250 | 178 | 0 | 149 | 149 | 0 | 0 | valid |
| I.13.12 | 202612063 | 7890 | 7494 | 395 | 1 | 227 | 227 | 0 | 0 | uncertain |
| I.12.11 | 202612061 | 8801 | 7374 | 1427 | 0 | 841 | 841 | 0 | 0 | valid |
| I.12.11 | 202612062 | 8197 | 7084 | 1113 | 0 | 309 | 309 | 0 | 0 | valid |
| I.12.11 | 202612063 | 8842 | 7812 | 1030 | 0 | 412 | 412 | 0 | 0 | valid |

Selected-winner counterexamples are saved in `outputs/lost-candidate-screen.json` with the in-domain input tuple, evaluated candidate/reference values, residual, and source-divisor interval result. I.13.12 seed 202612061 has two unresolved direct-equation comparisons and one unresolved subtree comparison; seed 202612063 has one unresolved direct-equation comparison. All other possible full-equation and subtree comparisons were disproved by witnesses, and no exact symbolic matches were found.

## Snapshot coverage and generation accounting

Coverage is derived from the actual generation IDs in `snapshots.jsonl` and `snapshot-commits.jsonl`, then checked against exported `attempted_generations` and `published_generations`. Generation 0 is the initial snapshot. A generation whose ID equals `published_generations` is published; only a generation greater than that value is an unpublished attempt. Thus the usual `published_generations = attempted_generations - 1` means the final attempted generation was unpublished, even though its earlier published snapshots and commits remain durable.

| Task | Seed | Snapshot IDs | Snapshot count | Durable commit IDs | Attempted generation ID | Published through ID | Initial + published IDs reconcile | Commit IDs match snapshots |
|---|---:|---|---:|---:|---:|---:|---|---|
| I.13.12 | 202612061 | 0–59 | 60 | 0–59 | 60 | 59 | True | True |
| I.13.12 | 202612062 | 0–40 | 41 | 0–40 | 41 | 40 | True | True |
| I.13.12 | 202612063 | 0–43 | 44 | 0–43 | 44 | 43 | True | True |
| I.12.11 | 202612061 | 0–51 | 52 | 0–51 | 52 | 51 | True | True |
| I.12.11 | 202612062 | 0–47 | 48 | 0–47 | 48 | 47 | True | True |
| I.12.11 | 202612063 | 0–51 | 52 | 0–51 | 52 | 51 | True | True |

### Checkpoint comparison against exported winners

The generated `results.json` stores these checkpoints under their complete run IDs, with trace sequence, snapshot ID, durable commit ID, exported winner training MSE, and the MSE difference. The checkpoints below are separate observations from separate tasks.

| Full run ID / task | Sequence | Generation | After-fit MSE | Exported winner MSE | After-fit minus winner | Snapshot / durable commit | Classification |
|---|---:|---:|---:|---:|---:|---|---|
| `feynman_I_13_12-202612062` / I.13.12 | 5272 | 41 | 24.5627038105 | 24.9398477057 | -0.3771438951 | generation 41 absent from snapshots and commit records | unpublished attempt; published through generation 40 |
| `feynman_I_12_11-202612062` / I.12.11 | 5272 | 41 | 31,745.4560513559 | 60.6900000209 | +31,684.7660513350 | snapshot and durable commit generation 41; equation occurs once among candidates, not leader | published; counter is 47 |
| `feynman_I_12_11-202612063` / I.12.11 | 6485 | 50 | 619.1812759431 | 21.3302653992 | +597.8510105439 | snapshot and durable commit generation 50; equation occurs once among candidates, not leader | published; counter is 51 |

For `feynman_I_13_12-202612062`, the trace at sequence 5272 records a completed fit at 108.685896 s. Its after-fit MSE is lower than the exported winner's training MSE, but generation 41 exceeds `published_generations = 40`; there is no generation-41 snapshot or durable commit. It was an unpublished attempt, not a retained or selected winner. For `feynman_I_12_11-202612062`, sequence 5272 at 87.554081 s has identical before/after training MSE 31,745.456051355894. Its generation-41 snapshot and commit are present and it is within the published counter. For `feynman_I_12_11-202612063`, sequence 6485 at 103.337007 s improves its training MSE from 623.5842918315844 to 619.1812759431002; generation 50 is within the published counter. Both I.12.11 checkpoint equations occur once among that generation's candidates, not as the generation leader.

## Selected equations and resource charges

### feynman_I_13_12 seed 202612061

`((x1 / (x2 / x4)) / (x3 / ((((x2 - x3) * (x2 - 7.9999999999948219)) * sin((-0.52259133465236807))) + 0.82768199020724298)))`

Expression size: 20 nodes. Search receipt charge: 96.437735 CPU seconds, 113.239778 wall seconds. Candidate export SHA-256: `e0214287859b0057be41cf6239cbe511616b630d7db53fa64467c300d7984ec0`.

### feynman_I_13_12 seed 202612062

`((sin((-0.6338538525892774)) + (((x2 / x3) / 2.7456406635924924) - (sin(((-6.7322049408581375) - (x2 / x3))) * 0.21713303691739705))) * (x3 + (x1 / 0.094341371404119093)))`

Expression size: 23 nodes. Search receipt charge: 95.760472 CPU seconds, 113.301143 wall seconds. Candidate export SHA-256: `8d9ccd44c0a44ab183322a33f9918051cbf6110884091c66eeb6e2e529a25898`.

### feynman_I_13_12 seed 202612063

`((x2 - ((x3 - (-0.011664679870110287)) * 1.0806914393522822)) / (x3 / (((x2 * (-5.0167176410802163)) + (3.3388565057433768 * (x1 + x0))) + ((x2 * x4) * 0.63844943863614656))))`

Expression size: 25 nodes. Search receipt charge: 95.390848 CPU seconds, 113.249917 wall seconds. Candidate export SHA-256: `9d9da8560c8324830ee8dbcbe8fe73de2158771910ab7a0545f9c3a7faad143a`.

### feynman_I_12_11 seed 202612061

`(((x1 + (((x3 + x2) * sin(x4)) + ((-0.43148188507018648) * sin(sin(x2))))) + ((x3 * sin(x4)) + sin(6.241917149997354))) * x0)`

Expression size: 24 nodes. Search receipt charge: 90.941320 CPU seconds, 113.234024 wall seconds. Candidate export SHA-256: `f9372945cd041b236c56b871d803733a96ce2a913a479d4b700561a3f02b01da`.

### feynman_I_12_11 seed 202612062

`(((7.0013744062155014 / (x1 / x2)) + (x0 - 2.2825411718714577)) * ((x1 * ((-3.5194558338829394) + x4)) * (sin((-6.4985141467899785)) * ((x0 + (-2.4793074553876333)) + x3))))`

Expression size: 24 nodes. Search receipt charge: 87.371577 CPU seconds, 113.308596 wall seconds. Candidate export SHA-256: `6019064293cc1785efa4fea2e506ad984e634b28b17578f98e1b9ac844235d72`.

### feynman_I_12_11 seed 202612063

`(((((0.28996336692163438 + x2) * x0) + x2) * (0.63775908060105502 + (sin(x4) * (2.2391777467088967 - sin(x3))))) - ((((-4.5851988391872771) + x2) * x1) + x2))`

Expression size: 25 nodes. Search receipt charge: 98.292915 CPU seconds, 113.275800 wall seconds. Candidate export SHA-256: `c878214908fda34d016663cd4c909fc89db3e86061544e6826b4afb05e8ed187`.

### Trace-only component evidence

Component matching used the revision-04 exact subtree matcher on trace before-fit and after-fit equations only. Snapshot records were excluded from component matching and are reported only as saved-generation coverage. A component match is not a campaign winner or a whole-law match. Exact matching retains the source-divisor check on the original subtree.

| Task | Seed | Components observed in trace | Components together in one trace expression | Earliest supporting trace sequence |
|---|---:|---|---|---|
| I.13.12 | 202612061 | x4*x0*x1, 1/x2, 1/x3 | none | x4*x0*x1: seq 300 (gen 2, 2.971s); 1/x2: seq 3617 (gen 28, 40.722s); 1/x3: seq 457 (gen 3, 4.820s) |
| I.13.12 | 202612062 | 1/x2, 1/x3 | none | 1/x2: seq 2114 (gen 16, 36.528s); 1/x3: seq 1854 (gen 14, 31.271s) |
| I.13.12 | 202612063 | 1/x2, 1/x3 | none | 1/x2: seq 1617 (gen 12, 18.460s); 1/x3: seq 294 (gen 2, 2.021s) |
| I.12.11 | 202612061 | x0, sin(x4), x1 | seq 1: x0 + sin(x4); seq 15: x0 + x1; seq 43: sin(x4) + x1; seq 552: x0 + sin(x4) + x1 | x0: seq 1 (gen 0, 0.013s); sin(x4): seq 1 (gen 0, 0.013s); x1: seq 2 (gen 0, 0.013s) |
| I.12.11 | 202612062 | x0, x2*x3*sin(x4), sin(x4), x1 | seq 17: x0 + x1; seq 18: x0 + sin(x4); seq 43: sin(x4) + x1; seq 45: x0 + sin(x4) + x1; seq 1881: x0 + x2*x3*sin(x4) + sin(x4) | x0: seq 0 (gen 0, 0.010s); x2*x3*sin(x4): seq 1881 (gen 14, 20.537s); sin(x4): seq 8 (gen 0, 0.132s); x1: seq 2 (gen 0, 0.011s) |
| I.12.11 | 202612063 | x0, x2*x3*sin(x4), sin(x4), x1 | seq 3: x0 + sin(x4); seq 26: x0 + x1; seq 56: sin(x4) + x1; seq 146: x0 + sin(x4) + x1; seq 6485: x0 + x2*x3*sin(x4) + sin(x4) + x1 | x0: seq 1 (gen 0, 0.005s); x2*x3*sin(x4): seq 6485 (gen 50, 103.337s); sin(x4): seq 3 (gen 0, 0.007s); x1: seq 2 (gen 0, 0.006s) |

I.13.12 reciprocals and the `x4*x0*x1` prefactor appeared in separate expressions in seed 061; neither reciprocal pair nor the complete law co-occurred in one expression. Seeds 062 and 063 each showed both reciprocal terms separately, with no expression containing them together.

I.12.11 seed 061 had `x0`, `x1`, and `sin(x4)` together by sequence 552, but no exact `x2*x3*sin(x4)` trace component. Seed 062 showed `x2*x3*sin(x4)` at sequence 1881 (alongside `x0` and `sin(x4)`), while seed 063 showed it at sequence 6485 together with `x0`, `sin(x4)`, and `x1`. The additive body `x1 + x2*x3*sin(x4)` and complete whole law were not recorded as exact trace subtrees.

Trace sequences are contiguous from 0 to the final saved sequence for all six runs. Candidate exports report `trace_dropped = 0`, and their trace counts agree with the saved sequence ranges. Captured snapshots likewise cover contiguous generations from 0 through the final listed generation; they remain diagnostics and are not used in the winner scorecard.

## Accounting and verification

| Scope | Invocations | CPU seconds charged | Wall seconds charged |
|---|---:|---:|---:|
| Existing predecessor receipts | 7 | 723.270748 | 723.457821 |
| Successor searches | 6 | 564.194867 | 679.609259 |
| Successor verifier, scorer, aggregator | 3 | 26.339527 | 12.052570 |
| Lifetime total | 16 / 16 | 1313.805142 / 1800 | 1415.119650 / 1800 |

`verify-program` returned `valid` with all nine new receipts completed, 16 lifetime invocations reserved, and no pending reservation. Final ledger event-chain head: `d5d74453ba3d8a2906adf50c11df56edb0354a78a5c0ccd113f60c71c14b0646`. The six target slots ran once each; no retries occurred.

## Reproduction and evidence

The `evidence/successor-r01/` tree is a byte-for-byte review copy of the admitted successor package’s program/admission records, six run receipts and reservations, candidate exports, traces, snapshots, commit records, latest snapshots, and verifier/scorer/aggregator receipts and outputs. `evidence/predecessor-receipts/` contains the seven predecessor receipt JSON files bound by the admission record. The portable `outputs/CANDIDATE_EXPORTS.SHA256` verifies the six frozen exports using paths relative to the evidence directory. The original runtime package remains at `/home/karlphillip/workspaces/Genetik-missed-law-search-diagnosis-20261206/out/missed-law-search-diagnosis-20261206/successor-r01`. The historical worktree remains pinned at `43a2d99b99188d7a3f78c12a50b1c9a25344ff5e`.

`outputs/results.json` contains the six-slot scorecard, equations, resource charges, symbolic/domain status, lost-candidate screen, trace-only component records, and full-run-ID checkpoint comparisons. The archived revision-04 component results are an explicit checksum-pinned input at `evidence/archived-trace-components.json`, distinct from generated output. From a clean checkout, create an empty output directory and run `python3 -B research/successor_campaign_results_20261209/source/analyze_successor_campaign.py --package-dir research/successor_campaign_results_20261209/evidence/successor-r01 --component-input research/successor_campaign_results_20261209/evidence/archived-trace-components.json --output-dir /tmp/successor-results-empty`. The analyzer validates the archived input SHA-256, then regenerates `results.json`, `lost-candidate-screen.json`, and `trace-components.json` from that input and the saved package. `source/screen_saved_observations.py` implements the lost-candidate, checkpoint, generation-classification, and complete-law scan. `EVIDENCE.SHA256` binds the report, analysis sources, pinned component input, score outputs, and copied package evidence.
