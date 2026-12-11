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

The original bounded symbolic stage completed but inspected zero equations: its input rule required a completed candidate export, and none existed. That original output is preserved at `evidence/assessment/exact-law-results.json` alongside the original aggregator output.

To use the retained traces without changing any receipt or ledger bytes, a separate read-only assessor checked trace prefixes within the unused symbolic-stage allowance. It inspected 4,318 unique `(task, expression)` pairs: 0 proved, 0 disproved, and 4,318 unresolved. Of these, 1,063 had source divisors whose nonzero status could not be established over `[1,5]^5`; 3,252 symbolic attempts ended in errors; and 3 reached the per-expression CPU deadline. The symbolic assessment exhausted its 150-second supplemental CPU budget before reaching I.12.11. Across saved prefixes there are 8,457 task-level unique I.13.12 expressions, of which 4,318 were checked, and 10,400 unique I.12.11 expressions, of which none were checked. Unchecked equations and the post-stop trace tails remain unknown. No law was proved or disproved.

The trace files contain 83,122 events in total, including the synthetic qualification; every saved line parses and the malformed-line count is zero. They end at forced process termination. The runner's final event count and dropped-record counter were never exported, so trace completeness and dropped records remain unknown. Per-run event counts, byte lengths, hashes, before-fit/scored/commit counts, and assessment coverage are in `RESULTS.json`.

## Qualification and stage outcomes

The included bounded synthetic qualification completed successfully on 512 five-input rows with the nonconstant target `y=x0`. It reached the training-loss threshold in generation 0, exported its own candidate, and had no dropped lineage events. It archived 211 subtrees and 83 were evicted, but this short run made no donor proposals. Donor-child scoring and commitment were already demonstrated by the separate focused synthetic qualification recorded in implementation PR #119; this bounded run qualified the exact packaged executable and gate path.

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
| Supplemental trace-only assessment | 150.016 CPU s / 153.133 elapsed s |
| Package preparation and compiler preflight upper bound | 129.12 CPU s / 167.84 elapsed s |
| One-time orchestration allowance | 8 CPU s / 8 elapsed s |
| **Conservative cumulative total** | **1,658.840 CPU s / 1,791.629 elapsed s** |
| **Approved ceiling** | **1,791 CPU s / 2,010 elapsed s** |

The setup figure is an upper bound, not a gate receipt: the recorded compiler attempts used 112.12 CPU-seconds and 140.84 elapsed seconds; one failed compile lacked a direct measurement and is conservatively bounded by 7 seconds for both measures. Package copy, generation, hashing, and read-only pin validation are allowed a further 10 CPU / 20 elapsed seconds. The full planned gate reservations were 1,651 CPU / 1,832 elapsed seconds; adding the 132/170 setup envelope and 8/8 orchestration allowance equals the approved caps. The supplemental assessor used unused capacity from the symbolic stage: together with the original symbolic-stage worker use, it remained below the 160 CPU / 200 elapsed worker caps. Its separate resource use is not in the live ledger charge.

The ledger has 17/17 receipts, 12 `cpu_limit` search outcomes, five completed qualification/assessment outcomes, no pending reservation, and final head `5256be5f75b86448f274c00e447d5ac6519fa37c00c9332236b7f561305ac2e7`. `verify-program` reports the ledger valid. Historical and original assessment outputs are preserved.

## Frozen criteria and recommendation

- **Exact recovery:** not demonstrated. There were zero proved exact witnesses; the partial prefixes and incomplete symbolic coverage leave the full-pool result unresolved for both laws.
- **Numerical recovery:** not evaluable. All three opt-in exports on each law are missing, so no finite held-out scores exist.
- **Paired benefit:** not evaluable. All six pairs lack both held-out scores; gains, ties, losses, and per-law recovery changes cannot be computed.

Keep the production default all-or-nothing. This campaign shows the frozen search work hit the worker CPU cap before producing exports and that the bounded symbolic stage needs trace-only inputs to assess such failures. It does not show whether subtree donors improve recovery. Any follow-up should first address exportable completion under the authorized search budget and qualify symbolic assessment of partial traces; a production policy change is not supported by these outcomes.

## Reproduction

From a clean checkout, run:

```sh
python3 -B research/expression_subtree_donor_pilot_results_20261211/analysis/verify_results.py
```

This verifies the evidence manifest, frozen package digest, receipt/event-chain accounting, trace-derived counts, paired outcomes, assessment checkpoint, and generated scorecard. The tested executable is stored as a tar archive member; the verifier hashes the exact executable bytes without placing an executable in the source tree. The repository hygiene test also passes. Verification uses no search, fit, held-out scoring, or ledger write.
