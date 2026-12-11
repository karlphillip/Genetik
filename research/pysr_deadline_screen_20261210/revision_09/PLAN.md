# r09 assessment repair and execution

Revision 08's frozen supplemental package consumed one invocation and failed
before reading held-out values. Its receipt is preserved. The error was a
path binding: the assessor opened the inventory document where it expected
the separate inventory-binding document. Because r08 had already reserved an
invocation, its runtime files and protocol remain immutable. Revision 09 fixes
that path and combines scoring with exact-law assessment in one ordered,
bounded invocation: all six frozen equations are numerically scored and
durably written first, then the capture inventory is checked symbolically.
The second invocation aggregates those saved outputs.

The source selection, six search receipts, candidate captures, dataset rows,
normalization, targets, and source-divisor requirements remain the r07 frozen
ones. Returned runner exports are reported independently from eligible
deadline-qualified captured equations. Each exact comparison is wall-bounded
to 0.25 seconds, with a 30-second soft stage deadline and 42-second hard
invocation wall cap. Completed comparisons are durably checkpointed and
repeated equations reuse results only when task, domain hash, and expression
hash all match. Unfinished comparisons are unresolved. The original source
divisors must be proven nonzero on each task's frozen `[1,5]^5` domain before
a candidate can count as a valid exact witness.

## Accounting

The r07 prospective metered total remains 826.319536216 CPU-seconds and
846.556088499 elapsed seconds, inclusive of the refused r06 admission and
r07 preflights. The r08 failed invocation added 3.280962 CPU-seconds and
3.353799559 elapsed seconds. The 8 CPU / 8 elapsed orchestration reserve
remains in force. Thus, before r09 stage reservations, the residual allowance
is 89.399502 CPU-seconds and 60.090111942 elapsed seconds.

The r09 package reserves two invocations:

| Stage | Worker CPU cap | Worker wall cap | Supervisor CPU reserve | Gate wall reserve | Charged ceiling |
|---|---:|---:|---:|---:|---:|
| Score six selections, then exact-check verified captures | 64 s | 42 s | 3 s | 3 s | 67 CPU / 45 elapsed s |
| Aggregate saved assessment | 4 s | 2.4 s | 3 s | 3 s | 7 CPU / 5.4 elapsed s |
| **Total** |  |  |  |  | **74 CPU / 50.4 elapsed s** |

This leaves 15.399502 CPU-seconds and 9.690111942 elapsed seconds after the
reserved work, within the approved overall caps. Package preparation,
admission, and command orchestration draw from the existing 8-second buffer;
their measured charges are listed separately in the revision evidence. The
r08 and r09 packages have separate supported bounded-program ledgers, and the
r09 accounting baseline pins the r07 and r08 ledger heads, file hashes,
receipts, and charges. No ledger is reset. Historical lifetime totals remain
uncertified because the standalone probe's CPU remains unknown.
