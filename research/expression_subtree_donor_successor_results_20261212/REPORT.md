# Subtree-donor archive successor: results

**Status: target campaign complete; numerical scoring complete; symbolic assessment and bounded campaign verification/aggregation stopped with recorded failures.** This is a development pilot on the two previously inspected tasks. The production all-or-nothing default remains unchanged.

## Decision

The opt-in arm achieved **0/3 numerical recoveries on each law** and **0 net recovery gains** over baseline. The paired recovery criterion fails. The exact-discovery criterion is **unresolved**, because the bounded symbolic assessor stopped before inspecting all captures. This pilot does not support a production change.

All six target pairs had finite held-out scores. Opt-in had lower continuous NRMSE in 3 pairs and higher NRMSE in 3. Mean paired ΔNRMSE (opt-in minus baseline) was **−0.043156** for I.13.12 and **+0.031941** for I.12.11. Lower is better.

## Selection, termination, and held-out results

Each runner reached its 104-second inner CPU handoff. The normal runner did not return and no trace was complete, so the frozen fallback selected the best eligible, durably acknowledged committed prefix. The gate receipts say `completed` because the wrapper exited normally after recording the CPU handoff; this does not mean the search returned normally. Every selection has candidate hash, run ID, monotonic timestamp, and acknowledgement time before the frozen cutoff. Returned winners were available in **0/12** slots; eligible prefix exports were available in **12/12**.

| Task | Seed | Arm | Export | Candidate | Nodes | Training MSE | Held-out NRMSE | Recovery | Equation |
|---|---:|---|---|---:|---:|---:|---:|---|---|
| feynman_I_13_12 | 202612061 | baseline | best_observed_committed_prefix | 672 | 12 | 40.6791 | 0.622853329 | no | `((((x2 - x3) * 4.3969808921575604) + sin((x0 * x2))) + 0.20478358359507229)` |
| feynman_I_13_12 | 202612061 | subtree-donor | best_observed_committed_prefix | 863 | 24 | 40.1928 | 0.611383409 | no | `((x3 * (sin(x4) - 4.9055728292049805)) - ((sin((1.0045440683269022 - x2)) - (sin(x1) - (sin(x3) + sin(x4)))) + (x2 * (-4.739076354759451))))` |
| feynman_I_13_12 | 202612062 | baseline | best_observed_committed_prefix | 1071 | 12 | 48.5965 | 0.678180504 | no | `(7.9999999998732463 + ((x2 + (-5.7742241211630496)) * (((-6.3837349145214362e-08) / sin(x4)) + x3)))` |
| feynman_I_13_12 | 202612062 | subtree-donor | best_observed_committed_prefix | 899 | 22 | 55.8742 | 0.698383899 | no | `(((x3 / x2) + x0) * (((x4 - ((-5.0315474704245196) + x3)) * (2.4016065741275296 + x4)) * (sin((-6.2452856831071228)) * (x2 + (-2.6511746285315501)))))` |
| feynman_I_13_12 | 202612063 | baseline | best_observed_committed_prefix | 1325 | 16 | 44.1717 | 0.646055441 | no | `(2.2009323998731039 / (x3 / (((x3 / (-0.2832992852562089)) + (x2 * x4)) + sin(((-5.7616531644515083) / x3)))))` |
| feynman_I_13_12 | 202612063 | subtree-donor | best_observed_committed_prefix | 1097 | 24 | 30.887 | 0.507852521 | no | `(((x0 * ((x2 + (-0.76565991716556803)) + (sin(sin(x3)) - x3))) / ((((-3.9232983264340779) - sin(x4)) + (1.8153580584845164 / x2)) * (-0.34344973230071552))) + x2)` |
| feynman_I_12_11 | 202612061 | baseline | best_observed_committed_prefix | 1722 | 13 | 249.636 | 0.536666912 | no | `((((x0 * sin(x4)) + (x1 + (-1.7772216935887926))) + sin(x3)) * 7.7208702022145825)` |
| feynman_I_12_11 | 202612061 | subtree-donor | best_observed_committed_prefix | 1351 | 19 | 181.296 | 0.455093616 | no | `(sin(sin(((x0 * 3.4430625861727666) - (-7.9999999999389271)))) + (x0 * (((sin(x4) / sin(0.10872250568794831)) + x0) + (-0.88144184499551925))))` |
| feynman_I_12_11 | 202612062 | baseline | best_observed_committed_prefix | 1429 | 22 | 109.568 | 0.354475327 | no | `(((1.5098009856547994 / (x1 / x2)) + x0) * ((x1 * ((-3.5566156390605621) + x4)) * (sin((-6.5716486915360726)) * ((x2 + (-1.4423823971736918)) + x3))))` |
| feynman_I_12_11 | 202612062 | subtree-donor | best_observed_committed_prefix | 1154 | 22 | 187.785 | 0.472586726 | no | `(sin(x4) * ((((-0.8924573063565544) + x0) * (x1 - ((x2 + x2) + ((-4.4136869867363648) * x2)))) - (x1 + ((-3.5964876993073052) * x2))))` |
| feynman_I_12_11 | 202612063 | baseline | best_observed_committed_prefix | 1478 | 21 | 140.261 | 0.374530399 | no | `((6.3832114013159913 - ((x4 * x2) / (sin(4.8354446762433128) * x4))) + (sin(x4) * ((x2 / (-0.026380258346309925)) / (x3 - 7.4017175292269428))))` |
| feynman_I_12_11 | 202612063 | subtree-donor | best_observed_committed_prefix | 1248 | 23 | 199.756 | 0.433814157 | no | `(((x4 + (-3.5454179546884084)) * (((x4 * sin(x3)) - (sin((x4 - x4)) / (((-5.9800256355582935) * 7.7363142163244181) / 2.841957243215548))) - 6.2100243076908086)) * x2)` |

The machine-readable slot rows retain each trace complete-line count and mark dropped-record counts unknown for these non-returning runs.

## Paired outcomes

| Law | Seed | Baseline NRMSE | Opt-in NRMSE | Δ opt-in − baseline | Recovery count outcome |
|---|---:|---:|---:|---:|---|
| feynman_I_13_12 | 202612061 | 0.622853329 | 0.611383409 | -0.0114699204 | no_change |
| feynman_I_13_12 | 202612062 | 0.678180504 | 0.698383899 | +0.0202033948 | no_change |
| feynman_I_13_12 | 202612063 | 0.646055441 | 0.507852521 | -0.13820292 | no_change |
| feynman_I_12_11 | 202612061 | 0.536666912 | 0.455093616 | -0.081573296 | no_change |
| feynman_I_12_11 | 202612062 | 0.354475327 | 0.472586726 | +0.118111399 | no_change |
| feynman_I_12_11 | 202612063 | 0.374530399 | 0.433814157 | +0.0592837586 | no_change |

| Law | Baseline recoveries | Opt-in recoveries | Mean paired ΔNRMSE |
|---|---:|---:|---:|
| feynman_I_12_11 | 0/3 | 0/3 | +0.0319406205 |
| feynman_I_13_12 | 0/3 | 0/3 | -0.043156482 |

Across the six paired seeds, the net recovery increase is **0**, below the required **2**; neither law has a recovery-count decrease (both counts are 0). The exact-discovery requirement (at least 2/3 opt-in seeds on each law) was **not established**. The first law has only a partial symbolic checkpoint; the second law has no inspected equations. A missing symbolic result is not a negative finding.

## Exact-law evidence and capture tails

The frozen definition requires symbolic equivalence plus valid original source divisors on `[1,5]^5`; a positive witness must be proved. The bounded assessor stopped at its 160-second worker CPU reservation. Its durable checkpoint contains **489 unique equations from the first I.13.12 baseline committed-prefix trace only**: 122 were disproved with valid source divisors, 108 remained unresolved with uncertain source-divisor checks, and 259 timed out. There were no proved witnesses. I.13.12 therefore has an unknown uninspected tail and no complete per-slot assessment; I.12.11 is uninspected. All twelve search traces are incomplete prefixes and reported dropped-record counts are unknown because the runner never returned.

## Donor archive activity and ancestry

The baseline arm has no donor events. In the opt-in arm, the six captures contain **767 donor-child proposal events**; **725 distinct proposed children** reached valid scoring and **699** reached a committed population. These are capture counts, not independent samples. Across generations, 31,531 distinct archived donor IDs were observed across the six runs; FIFO eviction means this is cumulative turnover, not archive capacity. Each run’s committed-prefix selection has an explicit lineage chain containing donor IDs (one or two per selected chain), with no unresolved parent link in the saved prefix. The source-parent scores in archive records are whole-parent training MSE; no standalone donor fitness was computed.

## Independent archived-evidence closeout

`closeout/independent_recompute.py` independently recounts the twelve compressed traces and the frozen numerical score file; its deterministic output is `closeout/INDEPENDENT-RECOMPUTATION.json`. The recomputation confirms 767 proposal events over 767 child identities, 725 distinct child identities with a valid score, 699 distinct committed child identities, and eight donor links across the six selected opt-in ancestry chains. The selected chains contain donor IDs `[1367]`, `[2517]`, `[4074]` for I.13.12 seeds 061–063 and `[3332, 653]`, `[1684, 809]`, `[1548]` for I.12.11 seeds 061–063. Every parent link in those six saved chains resolves.

The stage counts overlap: a child can appear at proposal, scoring, and commit, so these numbers must not be added as if they were separate candidates. Among the 767 proposed IDs, 41 have no scored record and one additional ID has a scored record marked invalid; the remaining 725 IDs have valid scores. There are 742 scored trace rows for 726 IDs (741 valid-scored rows and one invalid row), and 715 committed rows for 699 IDs. Thus, 26 of the 725 valid-scored IDs have no commit, while repeated scored or committed rows account for 16 extra rows at each stage. The trace binds those repeated rows to IDs and sequence numbers but has no attempt key that establishes whether they reflect refitting, reinsertion, or another internal transition. They are reported as repeated observations, not independent children. The 31,531 `donor_archived` rows likewise represent cumulative donor insertions across runs; they are not the archive's simultaneous capacity.

The paired outcomes recomputed from the six training-frozen slot scores are unchanged: I.13.12 mean paired NRMSE change (opt-in minus baseline) is **−0.0431564820088**; I.12.11 is **+0.0319406204796**. The six pair differences are recorded to full stored precision in the JSON. Both arms have 0/3 numerical recoveries on both laws, with no recovery-count gains or losses. The original #120 results are preserved separately by evidence-only [PR #122](https://github.com/karlphillip/Genetik/pull/122); their 0/12-export state remains the earlier historical attempt and is superseded for the completed successor comparison by the twelve prefix selections here. No bounded symbolic coverage has been expanded: the failed bounded assessor receipt, 489-expression checkpoint, unresolved tails, and package-setup accounting limitation remain as recorded above.

| Task | Seed | Proposals | Distinct proposed | Scored valid | Committed | Distinct donors observed | Donor IDs in selected ancestry |
|---|---:|---:|---:|---:|---:|---:|---|
| feynman_I_13_12 | 202612061 | 89 | 89 | 80 | 80 | 4282 | 1367 |
| feynman_I_13_12 | 202612062 | 103 | 103 | 93 | 87 | 4674 | 2517 |
| feynman_I_13_12 | 202612063 | 132 | 132 | 127 | 127 | 6055 | 4074 |
| feynman_I_12_11 | 202612061 | 155 | 155 | 151 | 144 | 5703 | 3332, 653 |
| feynman_I_12_11 | 202612062 | 128 | 128 | 124 | 111 | 5157 | 1684, 809 |
| feynman_I_12_11 | 202612063 | 160 | 160 | 150 | 150 | 5660 | 1548 |

## Gate outcomes and budget

| Stage | Outcome |
|---|---|
| Input audit | Completed; verified reused r05 synthetic qualification and all four frozen dataset hashes; zero target runs during qualification |
| 12 search slots | Completed once each in order; every inner runner stopped at CPU handoff; 12 eligible committed-prefix exports |
| Bounded campaign verifier | Charged `nonzero_exit`; acknowledgement mismatch (`ack_run_id` in capture vs expected `run_id`). A separate no-heldout offline reconciliation verified all 12 candidate, acknowledgement, and trace hashes. |
| Persisted numerical scorer | Completed; all 12 scores finite and durably saved before symbolic assessment |
| Bounded symbolic assessor | Charged `supervisor_cpu_limit`; checkpoint preserved (489 unique equations, partial coverage) |
| Bounded aggregator | Charged `nonzero_exit`; prefix candidates omit archive summary counters required by its output. Corrected offline aggregation reads saved scores and traces; its script and outputs are in this evidence package. |
| Final gate verification | Valid; 17/17 invocations, no pending reservation |

**Actual gate charges:** 1575.106322 CPU-seconds and 1507.335072 elapsed seconds; final event-chain head `4d63271f7455038e09897efde69747c32661f084b527285a1b5c479d7d6f9005`. **Authorized cap:** 1,679 CPU / 1,890 elapsed seconds. Gate reservation arithmetic was 1,607 CPU / 1,725 elapsed, plus 8/8 orchestration and a 64/157 setup allowance. The saved ledger shows no pending reservation.

The one-second offline scorecard reconciliation was measured at 1.04 CPU-seconds and 1.063 elapsed seconds. Historical r01 receipts and charges remain in the preserved history evidence. The r05 synthetic qualification was reused, not repeated. The package-preparation work before the bounded input-audit receipt did not have a dedicated process-tree CPU/wall receipt; therefore the full inclusive setup-plus-gate lifetime is **not independently certified**, even though gate charges and this measured reconciliation are below the authorized caps. This accounting limitation is preserved rather than assigning unknown setup cost as zero.

## Reproduction

Run `python3 -B verify_evidence.py` from this directory. The verifier checks the manifest, decompresses each trace and matches its frozen hash, validates candidate hashes and cutoff acknowledgements, independently recomputes all held-out NRMSE values, checks paired arithmetic and checkpoint classifications, and reconciles the 17 frozen invocation receipts with the final ledger. No target execution is part of reproduction.

Evidence files include the frozen package and protocol, all receipts/reservations, all twelve compressed traces and selections, selected candidate bytes, frozen train/held-out inputs, numerical scores, partial symbolic checkpoint, history and current ledgers, and the r05 qualification record.
