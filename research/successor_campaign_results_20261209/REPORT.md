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

Numerical recovery uses the frozen normalized-RMSE threshold `1e-6`; none of the six winners recovered numerically. The symbolic assessment reports `disproved` for every selected equation. The source-divisor interval checker certifies four equations as valid and returns uncertain for I.13.12 seeds 202612061 and 202612063. Those two uncertainty results are retained explicitly; neither is promoted to valid. The whole-law comparator separately found counterexamples for all six winners.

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

`outputs/results.json` contains the six-slot scorecard, equations, resource charges, symbolic/domain status, and trace-only component records. `source/analyze_successor_campaign.py` regenerates the analysis from a supplied package directory and the repository’s frozen scoring and component-analysis sources. `EVIDENCE.SHA256` binds the report, analysis source, score outputs, and copied package evidence.
