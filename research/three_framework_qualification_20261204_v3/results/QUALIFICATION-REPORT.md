# Three-framework benchmark path: synthetic qualification

Base SHA: `d5b637a839cdc27a0ca423839a07da0abfb0f66a`. This package uses disposable synthetic data only. It launches no benchmark targets or target controls. The metric is held-out RMSE divided by max(1, training-target RMS); recovery threshold is 1e-6.

## Qualification result

The v3 bounded package completed all 10 slots. All three real framework adapters and the separate Genetik rational control returned equations. The freeze stage retained the exact selected equation and run identity; the independent scorer reproduced every public training prediction vector. The aggregate and final package verifier passed.

PySR uses a two-iteration synthetic qualification stop while retaining the 100-second launch-clock graceful-stop ceiling and 120-second outer deadline. The adapter chooses the frozen scorecard winner from the hall-of-fame rows and requests predictions for that exact row index. Its selected row index and output equation are stored in the native output. This early-stop setting is qualification-only.

| Run | Framework | Process status | Equation available | Equation | Normalized held-out RMSE | Recovery ≤ 1e-6 | Domain | Startup s | Elapsed s | Process-tree CPU s | Charged CPU s | Charged wall s |
|---|---|---|---|---|---:|---|---|---:|---:|---:|---:|---:|
| qual-genetik | Genetik | completed | yes | `((sin(((-1.0999999999999999) * x0)) / (-2.2222222222222219)) + 0.25)` | 1.5515838457795457e-17 | yes | valid | 0.00046004308335614207 | 100.1666282529477 | 87.45132100000001 | 90.689493 | 103.1666282529477 |
| qual-pysr | PySR | completed | yes | `(sin(sin(x0 - (x0 / 2.744839503667605))) - (x0 / 0.46464959202784295)) + (x0 + (x0 + 0.2500003775725285))` | 0.002793796025702897 | no | valid | 9.536261427914724 | 72.73800134903286 | 64.946426 | 68.886709 | 75.73800134903286 |
| qual-pyoperon | PyOperon | completed | yes | `((1.18996179103851318 * 0.42018157243728638) - (((((-0.20731978118419647) * x0) - (-0.25000000000000000)) + sin((0.68499976396560669 * x0))) + sin(((-0.97267776727676392) * x0))))` | 2.758138912975021e-07 | yes | valid_no_source_divisors | 2.1115227340487763 | 100.61800432694145 | 90.192374 | 92.815844 | 103.61800432694145 |
| qual-rational-control | GenetikRationalControl | completed | yes | `((0.29999999999999999 + (0.20000000000000001 * x0)) / (1.0 + (0.24999999999999994 * x0)))` | 0.0 | yes | valid | None | 0.18168600997887552 | 0.238535 | 8.087715 | 3.1816860099788755 |

## Prediction and equation checks

Public predictions are compared at rtol=2e-7 and atol=2e-7. The rational control exports its vector as `public_model_predictions`; the scorer accepts that field and the search adapters’ `public_training_predictions`. PySR used indexed prediction for the selected hall-of-fame row.

| Run | Prediction check | Rows | Mismatches | Maximum absolute difference |
|---|---|---:|---:|---:|
| qual-genetik | match | 17 | 0 | 0.0 |
| qual-pysr | match | 17 | 0 | 2.220446049250313e-16 |
| qual-pyoperon | match | 17 | 0 | 7.889051545362236e-08 |
| qual-rational-control | match | 17 | 0 | 0.0 |

## Expression/domain fixtures

All prediction cases matched independently known values. Multivariate divisor validity uses a conservative coefficient interval lower bound; a retained source-domain hole is rejected even though the reduced quotient equals one away from the hole.

| Case | Expression | Domain result | Domain evidence |
|---|---|---|---|
| constant | `0.375` | valid_no_source_divisors | no source divisor |
| sinusoidal | `sin(x0)` | valid_no_source_divisors | no source divisor |
| integer-power | `x0**2` | valid_no_source_divisors | no source divisor |
| multivariate-rational | `(1+x0*x1)/(3+x0**2+x1**2)` | valid | valid: 1.0 |
| multivariate-rational-source-hole | `(x0-x1)/(x0-x1)` | invalid | invalid: 0.0 |

Capture boundary cases: on_time → equation retained (process status `completed`), first_saved_after_deadline → equation missing (process status `completed`), missing → equation missing (process status `completed_without_export`). The late fixture supplied a first-save elapsed time of 120.01 seconds; it is excluded by the same freezer predicate. The missing fixture remained missing. The v2 PySR real invocation also timed out without a bounded model export; its HOF files were not promoted to winners.

## Accounting

The v3 run ledger records the following 10 bounded invocations. Charges include each reserved supervisor allowance. See `receipt-charge-audit.json` for per-run totals and `frozen-program/runs/` for the receipts.
v3 charged CPU: **285.107414 s**. v3 charged wall: **312.742382 s**. The complete bounded package ran 6 qualification inputs plus freeze, score, aggregate, and final verification.

## Preserved qualification attempts

- v1 consumed one charged slot and retained the `unexpected target column` failure caused by CRLF in its generated CSV. It is unchanged in `../three_framework_qualification_20261204/` and has its own ledger (8.078119 CPU s; 3.150689 wall s).
- v2 completed all 10 slots but PySR hit the outer timeout with no exported model. Its aggregate and final-stage verifier failed closed; its inputs, hall-of-fame/checkpoint, receipts, and ledger package are preserved in `../three_framework_qualification_20261204_v2/` (334.563328 CPU s; 359.832479 wall s).
- v3 uses LF CSV rows, identity checks, the corrected integer PyOperon timeout, PySR indexed predictions, and final verification that checks the semantic and boundary stage outputs. It passed. None of these qualification-only attempts used target data.

Total bounded charges across preserved v1, v2, and passing v3 attempts: **627.748861 CPU s** and **675.725551 wall s**.
The unbounded synthetic PySR early-stop rehearsal before v3 returned in 77.252 seconds and confirmed two iterations complete with export; it is not included in the v3 bounded ledger. No process-tree CPU measurement was captured for that rehearsal.
