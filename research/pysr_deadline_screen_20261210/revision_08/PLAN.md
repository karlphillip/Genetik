# r08 supplemental assessment plan

This is an assessment-only continuation of the completed r07 campaign. It uses
the unchanged six r07 search receipts, the frozen `selection-freeze.json`, and
the verifier-produced deadline capture inventory. It performs no search and
does not modify the r07 package, receipts, captures, or ledger.

The normal bounded-program CLI freezes a separate three-invocation package
whose accounting baseline pins the r07 protocol digest, ledger head and file
hashes, all nine r07 invocation receipts (including the failed scorer), all frozen
assessment inputs, and the remaining prospective allowance. Numeric scoring
runs first and durably writes one record per scheduled slot. Exact-law
assessment follows and durably checkpoints each comparison. The aggregator
runs last and consumes those saved results.

Each equation is checked against the exact task target and the original source
divisor rule on the task's frozen `x0..x4 in [1,5]` domain. A candidate is a
proved witness only when symbolic equivalence is proved and every source
divisor is certified nonzero. Each comparison has a 0.25-second wall deadline
inside a 30-second soft assessment deadline and 42-second enforced stage wall.
unfinished checks remain unresolved. Results cache only under the key
`(task, frozen domain hash, expression hash)`. All deadline-qualified HOF
captures are included, not only the training-selected equation.

Returned runner exports and eligible captured equations have separate
availability fields. The selected equation remains the r07 training-only
selection. Held-out scoring uses the frozen normalization
`max(1, sqrt(mean(training_target^2)))` only after that selection was frozen.

The r07 prospective metered totals are 826.319536216 CPU-seconds and
846.556088499 elapsed seconds, inclusive of the refused r06 admission and r07
preflights. The existing orchestration reserve is 8 seconds of CPU and 8
seconds elapsed. With the approved caps of 927 CPU-seconds and 918 elapsed
seconds, r08 may consume at most 92.680463784 CPU-seconds and 63.443911501
elapsed seconds. The frozen r08 ceilings, including supervisor and bounded
gate allowances, are 85 CPU-seconds and 59.4 elapsed seconds across three
invocations. The supported runner reserves 3 wall seconds per invocation,
leaving
7.680463784 CPU-seconds and 4.043911501 elapsed seconds. The original scorer's failed 78 CPU-second,
30.027291792-second receipt remains charged and is not retried.

The historic lifetime accounting gap remains explicit: the standalone probe
has unknown CPU and only a 31.2-second elapsed lower bound. This supplemental
package does not reset or certify that history.
