# PySR full-duration deadline-capture qualification

Synthetic-only follow-up on base `d5b637a839cdc27a0ca423839a07da0abfb0f66a` (post-#98 main). This adds a full-duration PySR capture test to the prior v1–v3 qualification. No target searches or controls were run. The v1–v3 packages, receipts, scores, checksums, and ledgers remain unchanged.

## Result

The v5 bounded PySR search used the intended benchmark iteration setting (niterations=1,000,000), one CPU core, a stop request scheduled at 100 seconds from launch, and a 120-second outer deadline. The adapter did not return before the outer deadline, so the record does not establish that PySR completed its graceful stop. The bounded process timed out at 120.022100 seconds and returned no adapter JSON. Its native hall_of_fame.csv was complete and remained on disk. The file modification time was 119.644383 seconds after the bounded process reservation, a conservative upper bound on time from process launch because reservation preceded launch. That is before the deadline. The capture stage verified the complete CSV, selected the minimum-loss training-only HOF row (then complexity and equation-text tie breaks), bound its identity, equation and training predictions, and checked the file SHA-256. Thus the model remained available after the later timeout; process status is still timed_out.

The selected HOF row is index 14, complexity 25, training loss `5.9686148899368935e-24`:

```text
(sin(x0 + (x0 * 0.100000001127987)) * (((1.077195889812703 * x0) * (sin(x0 / -0.23893512184641713) * 2.311847449080399e-11)) + 0.4499999988701012)) + ((x0 * 7.572138720671257e-10) - -0.25)
```

The HOF artifact SHA-256 is 76087fc9ace4cc49f9a65ee85072413cc4c43c855b7a9d1607429425efe41a22. The frozen 17-value training prediction vector was evaluated from that exact row; a separate restricted AST evaluator independently reproduced all 17 predictions and the HOF training loss. The bounded scorer matched the stored vector with zero mismatches and maximum absolute difference 0. The v8 held-out normalized RMSE is 2.516688708000255e-12, below the 1e-6 recovery threshold. The source divisor is valid on [-1,1], with minimum absolute value 0.23893512184641713. PySR normal predict(..., index=14) was not available because its process was killed at the outer deadline; the saved equation and vector are bound to the exact HOF row, but this qualification does not claim that a public PySR prediction call returned.

See [CORRECTED-SCORECARD.md](CORRECTED-SCORECARD.md) for all four equations, independently recomputed errors, original search timings, CPU measurements, and charges. Genetik, PyOperon, and the rational control reuse v3 search outputs, with original timing and charge values sourced from v3 records. PySR values come from the full-duration v5 receipt. The generated v8 `SCORECARD.md` remains preserved as stage output; its elapsed/charge cells for replayed rows reflect replay-stage timing and are not the original search timings.

## Synthetic regressions and package path

The positive v8 package verifier requires exactly the four expected model rows, all equations available, and a matching nonempty native prediction vector for every row. The negative regression removes the PyOperon row and vector and is rejected for `expected_all_models` and `expected_matching_prediction_vector:qual-pyoperon`.

The scorer regression accepts Genetik's native `powi(x0,2)` spelling and matches independently known predictions `[0, 1, 1, 0.25]` on four rows with zero mismatches and maximum absolute difference 0. Capture boundary cases retain a durable equation first captured at 119.9 seconds even when process completion is later at 125 seconds; they reject a late equation, a partial export, and a missing export. Process status is recorded separately in each case.

All three saved framework outputs and the rational-control output were carried through bounded replay commands, then freeze, held-out scoring, aggregation, and final verification. The final v8 bounded package verifies as `valid`; its verifier reports four winners and four independently recomputed scores, all four equations available, all native-prediction comparisons matching, and no failures.

## Attempts and cumulative charges

Recoverable preparation issues and their receipts are retained in v4–v8. No attempt is deleted or reclassified as a search success:

| Package | Result | Charged CPU s | Charged wall s |
|---|---|---:|---:|
| v1 | CRLF training input column mismatch | 8.078119 | 3.150689 |
| v2 | PySR outer timeout, no exported model | 334.563328 | 359.832479 |
| v3 | Earlier qualification passed with a two-iteration PySR shortcut | 285.107414 | 312.742382 |
| v4 | Replay config omitted training path; failed before framework execution | 3.252920 | 3.364085 |
| v5 | One replay plus full-duration PySR timeout and HOF save | 131.081448 | 126.203191 |
| v6 | HOF capture succeeded but stage CLI treated `captured` as non-success | 6.966330 | 7.222297 |
| v7 | HOF capture/replays passed; SymPy exact identity exhausted score-stage limit | 61.977768 | 63.487393 |
| v8 | Corrected bounded capture, replay, freeze, score, aggregate and verify passed | 41.147384 | 43.390584 |
| **Cumulative bounded receipts** | **All attempts v1–v8** | **872.174711** | **919.393101** |

An earlier unbounded synthetic PySR rehearsal took 77.252 seconds and had no captured process-tree CPU measurement. It is disclosed separately and is excluded from bounded charges. The v5 timed-out search itself charged 128.000 CPU seconds and 123.022100 wall seconds, including its reserved supervisor allowance. The v8 package charged 41.147384 CPU seconds and 43.390584 wall seconds.

## Verification

The pinned v8 bounded program is `7c06b086296571427f2876ab0cb64f752a234e5eb0f1bb5b3e3b57504238a9b4`. `research_execution.py verify-program` reports `valid` for 11/11 invocations. The final stage reports `passed`, four winners, four assessment rows, semantic cases passed, capture boundaries passed, and no failures. The additive offline verifier recomputes all four held-out scores, verifies the PySR HOF hash and conservative pre-deadline timestamp, checks the prediction vectors and negative missing-export regression, and confirms the frozen package receipts.
