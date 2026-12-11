# Subtree-donor archive development pilot results

**Status: 12 target searches completed as bounded attempts; 12/12 reached the worker CPU limit; 0/12 candidate exports; held-out recovery unavailable.** This is a development pilot on the two previously inspected laws. The reviewed implementation remains opt-in; its default is still all-or-nothing crossover.

The six seed pairs ran once in the frozen order from source commit `fa0de4bb396bbf113dd1f160a91293baca554997`. No retries, substitutions, or snapshot promotion occurred. Each search was stopped by the gate after about 104 worker CPU-seconds, before its configured 117-second worker wall limit. The wrapper was killed before it wrote a candidate export. The already-flushed lineage prefixes and every failed receipt are retained.

The frozen task laws and anonymous variable mapping were `I.13.12 = x4*x0*x1*(1/x3 - 1/x2)` and `I.12.11 = x0*(x1 + x2*x3*sin(x4))`, assessed on `[1,5]^5`. Each task used 512 training rows and 2,048 disjoint held-out rows. The frozen score is `sqrt(held-out MSE)/max(1, training-target RMS)`; numerical recovery requires NRMSE `<= 1e-6`. Search configuration, seed order, and input hashes are in the pinned protocol. The search dispatcher received a training CSV path and seed only; formulas and held-out paths were loaded only by assessment-stage code.

## Paired scorecard

Held-out scores and paired deltas are unavailable because neither arm exported a selected equation. “Unresolved” means the saved partial trace does not establish exact discovery; it does not mean the complete search disproved the law.

| Task | Seed | Baseline | Opt-in | Worker CPU s: baseline / opt-in | Held-out NRMSE: baseline / opt-in | Paired outcome | Exact discovery from captured prefix |
|---|---:|---|---|---:|---|---|---|
| I.13.12 | 202612061 | CPU limit; export missing | CPU limit; export missing | 104.04 / 104.05 | unavailable / unavailable | unavailable | unresolved / unresolved |
| I.13.12 | 202612062 | CPU limit; export missing | CPU limit; export missing | 104.03 / 104.04 | unavailable / unavailable | unavailable | unresolved / unresolved |
| I.13.12 | 202612063 | CPU limit; export missing | CPU limit; export missing | 104.04 / 104.03 | unavailable / unavailable | unavailable | unresolved / unresolved |
| I.12.11 | 202612061 | CPU limit; export missing | CPU limit; export missing | 104.04 / 104.04 | unavailable / unavailable | unavailable | unresolved / unresolved |
| I.12.11 | 202612062 | CPU limit; export missing | CPU limit; export missing | 104.04 / 104.05 | unavailable / unavailable | unavailable | unresolved / unresolved |
| I.12.11 | 202612063 | CPU limit; export missing | CPU limit; export missing | 104.02 / 104.04 | unavailable / unavailable | unavailable | unresolved / unresolved |

No final equation or expression size was exported, so selected-winner scoring and ancestry are unavailable. A `before_fit` expression is not treated as a selected winner. The numeric scorer completed before symbolic work and wrote all 12 scheduled rows as missing exports. No held-out values were used during search or selection.

## Archive and donor observations

The baseline has the archive disabled. The opt-in traces recorded the following legal donor-child proposals and identity-linked scoring/commit events. Counts are from durable lineage events, not final in-memory counters.

| Task | Seed | Archive insertions observed | FIFO evictions derived | Legal donor children proposed | Proposed IDs with valid scored event | Proposed IDs committed |
|---|---:|---:|---:|---:|---:|---:|
| I.13.12 | 202612061 | 4,282 | 4,154 | 89 | 80 | 80 |
| I.13.12 | 202612062 | 4,674 | 4,546 | 103 | 95 | 87 |
| I.13.12 | 202612063 | 6,055 | 5,927 | 132 | 127 | 127 |
| I.12.11 | 202612061 | 5,703 | 5,575 | 155 | 151 | 144 |
| I.12.11 | 202612062 | 5,157 | 5,029 | 128 | 122 | 111 |
| I.12.11 | 202612063 | 5,660 | 5,532 | 160 | 150 | 150 |
| **Total opt-in** |  | **31,531** | **30,763** | **767** | **725** | **699** |

Each opt-in trace records more than 128 generation-0 insertions, so the 128-entry FIFO was full during generation 0. Every later `donor_archived` event therefore implies one eviction; the eviction column is derived as insertions minus 128 per run. Duplicate-subtree and maintenance-visit counters were not exported before termination. The code emits a lineage event only for a legal donor child, so rejected donor attempts and total donor draws are unknown; 767 is the observed legal-child count, not the total number of donor attempts. Of those legal children, 42 had no valid scored event and 26 valid-scored IDs had no commit event before the stop.

## Trace-only symbolic assessment

The original bounded symbolic stage completed but inspected zero equations: its input rule required a completed candidate export, and none existed. That original output is preserved at `evidence/assessment/exact-law-results.json` alongside the original aggregator output. Its paired checkpoint `evidence/assessment/supplemental-trace-exact-checkpoint.jsonl` remains byte-identical (SHA-256 `8d99169046bd23d264587c9cf389771648606e21db6a4970314406cb54e15c52`).

The archived constant `5.5906831021579961` reproduces the old checker's `RecursionError` in a fresh assessor process. The old path arms a 0.2 CPU-second `SIGPROF` deadline before the first lazy SymPy import. Interrupting initialization while checking `1/x0`, `1/x1`, and `1/x2` leaves the module partially initialized; the subsequent constant check then recurses. The deadline was therefore interrupting dependency initialization, rather than only the expression comparison. The repaired assessor imports and verifies its pinned SymPy before any per-expression timer is armed. Its focused regression proves a valid exact witness for each frozen law, disproves the archived constant with an interval counterexample at exact rational inputs, and refuses a positive proof for a source expression with divisor `x0-3`, which vanishes inside `[1,5]^5`.

A separately identified, metered read-only assessment (`supplemental-reanalysis-r01`) then inspected the saved trace expressions. It used the archived training/search traces only; it did not alter a receipt, campaign ledger, candidate selection, or held-out score. Across the 12 law × arm × seed pools, it inspected 20,054 pool observations (repeated expressions across pools are counted again): **0 proved, 20,039 disproved, 15 unresolved, 0 checker errors, 0 timeouts, 0 uninspected**. All 12 pools had complete captured-prefix coverage. With repeated task-expression hashes cached, the checkpoint contains 18,857 unique task-expression rows: **0 proved, 18,842 disproved, 15 unresolved**. The aggregate classifications equal their inspected denominators.

Pool coverage by law, arm, and seed follows. “Inspected” equals the number of unique expressions in each saved pool; repeated appearances in another arm or seed are counted there again. `D/U` are disproved/unresolved; every other status count is zero.

| Law | Arm | Seed | Inspected | D / U | Uninspected |
|---|---|---:|---:|---:|---:|
| I.13.12 | baseline | 061 | 1,670 | 1,670 / 0 | 0 |
| I.13.12 | baseline | 062 | 1,559 | 1,559 / 0 | 0 |
| I.13.12 | baseline | 063 | 1,720 | 1,719 / 1 | 0 |
| I.13.12 | subtree-donor | 061 | 1,119 | 1,118 / 1 | 0 |
| I.13.12 | subtree-donor | 062 | 1,326 | 1,325 / 1 | 0 |
| I.13.12 | subtree-donor | 063 | 1,636 | 1,632 / 4 | 0 |
| I.12.11 | baseline | 061 | 2,083 | 2,082 / 1 | 0 |
| I.12.11 | baseline | 062 | 1,874 | 1,874 / 0 | 0 |
| I.12.11 | baseline | 063 | 1,919 | 1,918 / 1 | 0 |
| I.12.11 | subtree-donor | 061 | 1,829 | 1,829 / 0 | 0 |
| I.12.11 | subtree-donor | 062 | 1,579 | 1,578 / 1 | 0 |
| I.12.11 | subtree-donor | 063 | 1,740 | 1,735 / 5 | 0 |

For positive results, the assessor retains the original-divisor requirement: every source divisor must be proved nonzero on `[1,5]^5` before exact symbolic equality can establish a law. The unresolved 15 expressions have a source divisor not proved nonzero on the domain; exact positive proof is withheld. The 20,039 disprovals use outward-rounded interval counterexamples at exact rational inputs, so they remain disproved even when a different source divisor is uncertain. No saved expression yielded a proved whole-law witness. This means no captured-prefix exact discovery was established; it does not prove that the stopped searches never found a law outside the captured prefixes. There were no uninspected equations in the saved prefixes, but post-stop trace tails remain unknown. A trace-only proof would establish captured discovery; held-out winner scores still require a frozen export.

The trace files contain 83,122 events in total, including the synthetic qualification; every saved line parses and the malformed-line count is zero. They end at forced process termination. The runner's final event count and dropped-record counter were never exported, so trace completeness and dropped records remain unknown. Per-run event counts, byte lengths, hashes, before-fit/scored/commit counts, and assessment coverage are in `RESULTS.json`.

## Historical qualification and stage outcomes

The earlier short bounded synthetic qualification completed on 512 five-input rows with target `y=x0`. It reached the loss threshold in generation 0; it did not exercise budget exhaustion and made no donor proposals. It is not treated as export-handoff qualification. The original direct r04 export-handoff result and CSV are preserved unchanged; the later failed gate package that shares their parent directory is separately indexed under `evidence/qualification/export-repair-r04-failed/`.

For the export repair, the synthetic task was `sin(x0)+x1*x2-x3/(x4+6)` on 512 rows, with MSE well above the `1e-24` early-loss threshold. The exact archived campaign runner binary (SHA-256 `4f4ae0be93dea7efe9375895db2fd748a54c719a414dc04d547da1b29cfebb03`) ran in both arms. A live trace consumer chose only valid scored candidates from committed populations, using the normal training order (MSE, node count, expression text), and atomically fsynced the candidate export while the runner was still running. In the final normal bounded-CLI qualification `export-handoff-gate-r03`, both arms reached the worker's internal handoff stop, wrote a candidate, and passed `verify-program` with 2/2 completed invocation receipts. The baseline and donor exports respectively have SHA-256 `f3ac67b599d4ff41f3be9e47c7c424c9b23d5ff4c46f55c16e3b1c1eda717686` and `fe6a3d6a2c7d14c0117a0ff21d72f5d42bdd2f8da8b4678b5281ac511638977f`; each selected candidate had training MSE 14.394 and came from generation 0, candidate 88. The baseline durable acknowledgement was at 9.908 seconds and worker elapsed was 10.119 seconds; donor acknowledgement was at 9.822 seconds and worker elapsed was 10.075 seconds. Both were acknowledged before the 11-second worker wall cutoff. Candidate files, traces, wrapper receipts, normal gate receipts, frozen packages, and ledger snapshots are retained in their separately named `export-handoff-gate-r01` through `r03` directories. Earlier failed rehearsals are preserved: r01 failed at wrapper startup because a disposable output directory already existed; r02 ran the actual runner but hit the worker wall handoff before a committed population was available. Neither result was overwritten or counted as a pass.

The successful normal gate reserved per invocation 10 worker CPU-seconds plus 3 supervisor CPU-seconds, and 11 worker wall-seconds plus the gate's fixed 3-second supervisor wall allowance: 13 CPU-seconds and 14 startup-inclusive elapsed seconds total per arm. The wrapper stopped the runner at 7.35 worker CPU-seconds, with a 0.4-second worker wall reserve at the 11-second boundary for final trace drain and durable export. Observed charged totals for the two successful invocations were 21.361 CPU-seconds and 26.586 elapsed seconds. The target worker consumed 15.361 CPU-seconds and 20.586 seconds of worker elapsed; reported supervisor CPU was a 1.301-second lower bound. The successful gate's `verify-program` result is retained. The disposable r01/r02 gate attempts and charges are also counted in the cumulative accounting below.

## Successor export-repair qualification (r05)

The earlier r03 gate rehearsal sampled its acknowledgement time before candidate writing completed. It is retained as historical qualification, but that timestamp alone does not establish a post-rename, post-directory-sync handoff. The separately identified r05 package qualifies the corrected handoff using the archived runner, the real bounded `run-program` supervisor, and synthetic rows only. It does not modify any of the 12 target outcomes or the original qualification receipts.

The wrapper writes candidate bytes to a content-addressed immutable path, fsyncs the file, renames it, and fsyncs the parent directory. Only after those operations does it sample `candidate_durable_monotonic_ns`. It then writes and fsyncs a separate acknowledgement record binding the run ID, candidate SHA-256, `CLOCK_MONOTONIC`, boot ID, and cutoff. The qualification receipt records `acknowledgement_complete_monotonic_ns` after the acknowledgement record and its directory are durable. Eligibility requires this completed acknowledgement timestamp to be at or before the cutoff. Candidate files are never overwritten, so a later write cannot replace an earlier eligible candidate.

| Arm | Normal runner return | Wrapper comparison and durable export | Budget exhaustion export |
|---|---|---|---|
| Baseline | ID 61, `x0`, 1 node, training MSE 0; training-loss threshold stop | Exact ID/equation/size/MSE agreement; 39 candidates tied at minimum score. Candidate durable at monotonic ns 1414469215550574, acknowledgement complete at 1414469218825256, cutoff 1414478637027311. | ID 88, `((x1 / 0.34446675030050011) + (-0.016988772482368242))`, 5 nodes, MSE 14.394; explicitly `best_observed_committed_prefix`. Acknowledgement complete at 1414478368309936 before cutoff 1414479826538332. |
| Subtree donor | ID 61, `x0`, 1 node, training MSE 0; training-loss threshold stop | Exact ID/equation/size/MSE agreement; 39 candidates tied at minimum score. Candidate durable at monotonic ns 1414491232036531, acknowledgement complete at 1414491233137361, cutoff 1414500548886812. | ID 88, same 5-node committed-prefix equation, MSE 14.394; explicitly `best_observed_committed_prefix`. Acknowledgement complete at 1414500298301562 before cutoff 1414501843380203. |

Both synthetic fixtures use 512 rows. The normal-return fixture has all-zero inputs and target 0, intentionally allowing a genuinely accurate, zero-MSE return. The runner stopped normally on its loss threshold and the wrapper accepted the result; the old `MSE > 1e-24` assertion is restricted to the separate nonlinear budget-exhaustion fixture. That hard fixture remains above `1e-24` in both arms and runs to the CPU handoff. Its saved trace is a well-formed captured prefix, not a complete run trace, because the runner did not return.

The exact-tie case exposed and corrected the first wrapper comparison: 39 candidates shared the minimum training key, including duplicate `x0` rows with different IDs. Since the library comparator orders by MSE, node count, then expression text and does not distinguish identical duplicates by ID, a completed run now uses the runner-returned ID and checks it against its committed trace and minimum key. If the runner does not return or the trace is incomplete, the successor exports only the best acknowledged committed prefix, labels it `best_observed_committed_prefix`, and never describes it as the final winner. It ignores a partial final JSON line. The truncated-trace regression confirms complete prior lines remain usable while the incomplete line is not scored or selected.

A forced write regression began candidate 6b359181ce4c0069db51dbc5390c2026d94d126d6c6bbf7b0a996a85fa66f760 at monotonic ns 1414788634975339, before cutoff 1414788884641282, and completed its acknowledgement at 1414788911772474, after cutoff. The candidate was excluded and the prior eligible candidate 11 with hash c898f0cb6781e2b7c0635520f6b6ea9858e78fcca297e29a2a86f164cf58afcd remained selected and unchanged. The regression also verifies an exact-score candidate is accepted.

The first new disposable r04 gate invocation is preserved as a failed qualification attempt. It charged 4.199 CPU / 4.653 elapsed seconds; its completed runner returned an exact tie, which the then-current checker rejected due to candidate-ID disagreement. A later `verify-program` refused that package because the pinned helper bytes had changed after freeze. The original r04 `RESULTS.json` and CSV remain byte-identical; this separate failed gate package and its ledger snapshot are identified by program ID `subtree-export-handoff-gate-20261211-r04`.

The corrected r05 bounded package verified both arm receipts, in order, with no pending reservation. It charged 23.821 CPU / 27.240 elapsed seconds. Worker CPU was 8.844 / 8.977 seconds, with supervisor CPU lower bounds 0.538 / 0.574 seconds; worker elapsed was 10.613 / 10.627 seconds. Per arm it reserved 9 worker CPU + 3 supervisor CPU seconds and 11 worker elapsed + 3 fixed supervisor elapsed seconds: 12 CPU / 14 startup-inclusive elapsed seconds. It reserved 24 CPU / 28 elapsed seconds total. Together with the one failed r04 slot reservation (13 CPU / 14 elapsed), the gate reservations used 37 of the prior 38.567 CPU seconds and 42 of the prior 100.940 elapsed seconds. The focused regression itself measured 0.102 process CPU / 0.383 elapsed seconds outside gate receipts. The r05 ledger head is `2c8a5b7bec112b05b3f461751994793e4ca7cd6d528ee5cf4b1b48b31317a974`.

The campaign verifier completed and froze 12 missing-export slots. The numerical scorer completed and persisted those 12 missing rows before symbolic assessment. The bounded symbolic stage and aggregator both completed; the former's zero-inspection outcome and the latter's missing-as-false aggregate are preserved as historical outputs. The corrected scorecard does not count unavailable pairs as ties or losses.

## Resource and ledger reconciliation

Per target search, the gate applied a 104-second worker CPU cap, an 8-second supervisor CPU allowance, and a 117-second worker wall cap plus a fixed 3-second supervisor wall allowance (120 seconds startup-inclusive overall). All 12 stops were CPU-limit outcomes, not elapsed-time timeouts. Per-slot actual and charged values are in `RESULTS.json` and the receipts.

| Resource | Actual or charged |
|---|---:|
| Target worker CPU across all 17 gate invocations | 1,255.704 s |
| Supervisor CPU reported across all 17 invocations (lower bound) | 68.157 s |
| Gate actual combined CPU | 1,323.861 s |
| Gate CPU charge, including fixed supervisor allowances | 1,371.704 s |
| Target elapsed across all 17 invocations | 1,262.041 s |
| Supervisor elapsed reported | 2.141 s |
| Gate observed elapsed | 1,264.182 s |
| Gate elapsed charge | 1,462.656 s |
| Original failed supplemental symbolic assessor | 150.016 CPU s / 153.133 elapsed s |
| Corrected supplemental trace reanalysis | 26.658 CPU s / 35.029 elapsed s |
| Package preparation and compiler preflight upper bound | 129.12 CPU s / 167.84 elapsed s |
| One-time orchestration allowance | 8 CPU s / 8 elapsed s |
| Synthetic handoff rehearsals (worker + custom supervisor) | 32.210 CPU s / 40.071 elapsed s |
| Normal bounded-gate synthetic attempts, including failed receipts | 34.725 CPU s / 42.331 elapsed s |
| Focused assessor regression replay (offline; outside gate receipts) | 16.118 CPU s / 16.224 elapsed s |
| Successor export repair gate charges (failed r04 + passed r05) | 28.020 CPU s / 31.893 elapsed s |
| Export repair focused regressions (outside gate receipts) | 0.102 CPU s / 0.383 elapsed s |
| **Conservative cumulative total after qualification** | **1,780.555 CPU s / 1,941.337 elapsed s** |
| **Approved ceiling** | **1,791 CPU s / 2,010 elapsed s** |

The setup figure is an upper bound, not a gate receipt: the recorded compiler attempts used 112.12 CPU-seconds and 140.84 elapsed seconds; one failed compile lacked a direct measurement and is conservatively bounded by 7 seconds for both measures. Package copy, generation, hashing, and read-only pin validation are allowed a further 10 CPU / 20 elapsed seconds. The full planned gate reservations were 1,651 CPU / 1,832 elapsed seconds; adding the 132/170 setup envelope and 8/8 orchestration allowance equals the approved caps. The supplemental assessor used unused capacity from the symbolic stage: together with the original symbolic-stage worker use, it remained below the 160 CPU / 200 elapsed worker caps. Its separate resource use is not in the live ledger charge.

The focused assessor regression replay itself used 16.118 CPU-seconds of process-tree CPU and 16.224 elapsed seconds; this offline test is recorded separately. After the export-repair qualification, the conservative cumulative total is 1,780.555 CPU / 1,941.337 elapsed seconds, leaving 10.445 CPU / 68.663 elapsed seconds by actual-charge accounting. After counting the 37 CPU / 42 elapsed seconds of new invocation reservations and the focused test's 0.102 CPU / 0.383 elapsed seconds, unreserved room in the prior envelope is 1.465 CPU / 58.557 elapsed seconds. The old campaign ledger remains 17/17 receipts with no pending reservation and unchanged head `5256be5f75b86448f274c00e447d5ac6519fa37c00c9332236b7f561305ac2e7`; the r04/r05 qualification ledgers are separate.

## Frozen criteria and recommendation

- **Exact recovery:** not demonstrated. There were zero proved exact witnesses; the partial prefixes and incomplete symbolic coverage leave the full-pool result unresolved for both laws.
- **Numerical recovery:** not evaluable. All three opt-in exports on each law are missing, so no finite held-out scores exist.
- **Paired benefit:** not evaluable. All six pairs lack both held-out scores; gains, ties, losses, and per-law recovery changes cannot be computed.

Keep the production default all-or-nothing. The archived target campaign still shows 12/12 worker CPU-limit outcomes and 0/12 exports, so no held-out winner comparison or donor benefit is established. The corrected trace screen provides no proved whole-law witness in any captured prefix. The smallest successor remains the same 12 task/seed/arm searches, then verifier, numerical scorer, bounded symbolic assessor and aggregator: 1,679 CPU / 1,890 elapsed seconds maximum, including 1,539 CPU / 1,712 elapsed seconds of stage reservations, 8/8 coordinator allowance, and the 132/170 package setup envelope. Only 1.465 CPU / 58.557 elapsed seconds remain after current qualification reservations; an additional prospective allocation of at least 1,677.535 CPU / 1,831.443 elapsed seconds is needed to admit that successor under the existing envelope. Keep target execution pending separate authorization. Do not change archive or crossover policy unless the paired held-out results satisfy the predeclared criteria.

## Reproduction

From a clean checkout, run:

```sh
python3 -B research/expression_subtree_donor_pilot_results_20261211/analysis/verify_results.py
```

This verifies the evidence manifest, frozen package digest, receipt/event-chain accounting, trace-derived counts, paired outcomes, assessment checkpoint, and generated scorecard. The tested executable is stored as a tar archive member; the verifier hashes the exact executable bytes without placing an executable in the source tree. The repository hygiene test also passes. Verification uses no search, fit, held-out scoring, or ledger write.
