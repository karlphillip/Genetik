# Numerical resource accounting

## Authorization and measurement

Authorized allowance: 480 parent+descendant process-CPU seconds and 900
monotonic elapsed seconds. Compilation and fetching are separate. The screen
itself was capped at 360 CPU / 600 elapsed and reserved at least 90 CPU / 180
elapsed for its later scoring and analysis.

`results/process-accounting.jsonl` records each waited process using Linux
`wait4` child resource usage and monotonic wall time. This includes descendants
waited by the command. The screen additionally records each native child's
CPU/elapsed in `process.jsonl` and cumulative totals in `screen-totals.json`.
Shared trace and dual-screen work is counted once in actual global totals;
per-arm conservative standalone cost is reported separately.

Measured process-tree work across the 17 outer-ledger rows is **213.552415
CPU seconds and 234.598378 elapsed seconds**. This includes all failed
post-processing attempts, regression runs, archive compression and checksum
verification. The 72-ID screen alone used 172.195585 CPU / 179.371975 elapsed
seconds by the outer meter (the screen's inner meter recorded 172.101674 /
179.275177).

## Conservative unmetered allowance

The audit/harness qualification command was run once before `account.py` had
been introduced. Its duplicate exact audit, mock tests and seed contract are
charged with a conservative **6 CPU / 6 elapsed seconds** upper bound. After
the screen, a few short read-only summary-print commands ran outside the meter;
they are charged with a conservative **1 CPU / 1 elapsed second** upper
bound. Final hash/verification commands outside the process ledger are charged
with one more conservative **1 CPU / 1 elapsed second**. The build-time
seed-contract execution is included in the 6/6 bound. All further tests,
screen, scorer, domain/witness analysis and report calculations are measured
in the ledger. Compilation remains separately excluded as authorized.

Including the 6/6, 1/1 and 1/1 conservative upper bounds, the campaign charge
is **221.552415 CPU / 242.598378 elapsed seconds**, below the authorized 480/900.
The 18 MB compressed archive contains 2,460 tar members (including directory
entries); `RAW_SHA256SUMS` covers every regular raw file in the locally
retained expanded tree.

## Failed operational attempts retained

There were four failed post-processing/analysis invocations, all after the
360 search/refit invocations had succeeded:

1. `postprocess.py` used an incorrect schedule field name in a diagnostic
   summary after writing the candidate manifest. It did not affect the saved
   candidate outputs. The fix added byte-for-byte reuse validation.
2. The scoring, domain and witness subprocesses completed, then analysis
   expected the schedule in the result directory. The schedule path was made
   explicit; scores and witnesses were not regenerated for this correction.
3. Analysis attempted to JSON-serialize `Decimal` coefficient shapes. Shapes
   are now serialized as decimal strings, with numeric absolute differences
   retained separately.
4. The enhanced summary lacked a `statistics` module import. The import was
   added and the analysis reran successfully.

Two additional attempts to format the final ledger sum used incorrect
one-line Python quoting/key spelling. They performed no search or score work,
were charged in the same ledger, and the final total above comes from a
successful `wait4`-accounted reconciliation.

All failed attempt CPU/elapsed charges are included in the outer ledger. No
dataset, trace, screen or refit was retried, replaced, censored or refilled.
The score/domain/witness records remain from the completed scoring run and
match all 360 manifest rows.

## Totals after packaging

The final authorized total above includes measured compression and checksum
work plus all conservative charges. More than half of the 480 CPU-second
allowance and over 11 minutes of the 900-second elapsed allowance remain.
