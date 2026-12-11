# r10 supplemental assessment continuation

Revisions 08 and 09 are preserved as failed bounded-package attempts. Their
receipts record path-binding and receipt-inventory validation errors before
any held-out score was written. Their consumed charges remain included in the
prospective accounting. The r10 package fixes the receipt inventory check:
it validates all nine r07 invocations (qualification, six target searches,
verifier, and scorer) while requiring the six scheduled search IDs.

The r10 package uses the unchanged r07 frozen selection, training and held-out
rows, normalization, verified deadline-qualified capture inventory, and
source-divisor rules. It carries hashes of the r07, r08, and r09 package
protocols, ledgers, event chains, and receipts. One bounded scoring-stage
invocation first writes numerical scores for all six training-frozen
equations durably, then performs exact-law checks on the full verified capture
inventory. It distinguishes runner-returned exports from captured equations.
Each symbolic check has a 0.25-second wall limit inside a 30-second soft
assessment deadline and 42-second hard stage limit. Completed checks are
checkpointed and cached only under matching task, domain, and expression
hashes; all unfinished checks are unresolved. A witness counts only when the
symbolic proof succeeds and all source divisors are certified nonzero over
the frozen `[1,5]^5` task domain. The second bounded invocation aggregates
the saved score and exact-assessment files.

## Budget

The r07 prospective metered total is 826.319536216 CPU-seconds and
846.556088499 elapsed seconds, inclusive of the refused r06 admission and r07
preflights. The failed r08 invocation added 3.280962 CPU-seconds and
3.353799559 elapsed seconds. The failed r09 invocation added 3.283378 CPU-
seconds and 3.362023270 elapsed seconds. Including both failures and the
existing 8 CPU / 8 elapsed orchestration reserve leaves 86.116123784 CPU-
seconds and 56.728088671 elapsed seconds.

| Stage | Worker CPU cap | Worker wall cap | Supervisor CPU reserve | Gate wall reserve | Charged ceiling |
|---|---:|---:|---:|---:|---:|
| Score six selections, then exact-check verified captures | 64 s | 42 s | 3 s | 3 s | 67 CPU / 45 elapsed s |
| Aggregate saved assessment | 4 s | 2.4 s | 3 s | 3 s | 7 CPU / 5.4 elapsed s |
| **Total** |  |  |  |  | **74 CPU / 50.4 elapsed s** |

The remaining headroom is 12.116123784 CPU-seconds and 6.328088671 elapsed
seconds. Preparation, gate admission, and other orchestration remain charged
against the existing 8-second buffer; measured preflight and freeze costs are
listed separately. No ledger is reset. The historical accounting gap remains
explicit: standalone-probe CPU is unknown and elapsed time has a 31.2-second
lower bound.
