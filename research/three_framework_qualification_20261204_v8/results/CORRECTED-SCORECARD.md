# Corrected scorecard: full-duration synthetic PySR qualification

The numerical scores are recomputed by the v8 independent assessor from the frozen equations and held-out CSVs. For Genetik, PyOperon, and the rational control, search timing and charges come from the original v3 frozen winner records and receipts; v8 replay-stage timings are not search timings. PySR timing and charges come from its v5 full-duration bounded receipt.

| Run | Process status | Equation | NRMSE | Recovery | Domain | Startup s | Search elapsed s | Process-group CPU s | Measured target CPU s | Charged CPU s | Charged wall s |
|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| qual-genetik | completed | `((sin(((-1.0999999999999999) * x0)) / (-2.2222222222222219)) + 0.25)` | 1.55158384578e-17 | yes | valid | 0.000460043083356 | 100.166628253 | 87.451321 |  | 90.689493 | 103.166628253 |
| qual-pysr-full-duration | timed_out | `(sin(x0 + (x0 * 0.100000001127987)) * (((1.077195889812703 * x0) * (sin(x0 / -0.23893512184641713) * 2.311847449080399e-11)) + 0.4499999988701012)) + ((x0 * 7.572138720671257e-10) - -0.25)` | 2.516688708e-12 | yes | valid |  | 120.022100173 | 97.77 | 103.716645 | 128 | 123.022100173 |
| qual-pyoperon | completed | `((1.18996179103851318 * 0.42018157243728638) - (((((-0.20731978118419647) * x0) - (-0.25000000000000000)) + sin((0.68499976396560669 * x0))) + sin(((-0.97267776727676392) * x0))))` | 2.75813891298e-07 | yes | valid_no_source_divisors | 2.11152273405 | 100.618004327 | 90.192374 |  | 92.815844 | 103.618004327 |
| qual-rational-control | completed | `((0.29999999999999999 + (0.20000000000000001 * x0)) / (1.0 + (0.24999999999999994 * x0)))` | 0 | yes | valid |  | 0.181686009979 | 0.238535 |  | 8.087715 | 3.18168600998 |

For PySR the process-group CPU field is the bounded runner’s measured group aggregate; the receipt also reported 103.716645 s target CPU. The supervisor observed an orphaned process group after enforcing the 120 s deadline. Process status remains `timed_out` even though the equation was recovered from the on-time saved HOF artifact. PySR startup timing was unavailable because adapter startup output was not emitted.
