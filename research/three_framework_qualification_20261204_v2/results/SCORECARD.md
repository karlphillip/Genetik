# Synthetic three-framework path qualification

No target data or target execution is part of this package. Process status and equation availability are separate fields.

| Run ID | Framework | Process status | Equation | NRMSE | Recovery | Domain | Startup s | Elapsed s | Process-tree CPU s | Charged CPU s | Charged wall s |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---:|
| qual-genetik | Genetik | completed | `((sin(((-1.0999999999999999) * x0)) / (-2.2222222222222219)) + 0.25)` | 1.55158384578e-17 | yes | valid | 0.0012758100190545917 | 100.16609626705758 | 89.166998 | None | None |
| qual-pysr | PySR | timed_out | `MISSING` |  | no | not_assessable_missing_equation | None | 120.03519731399138 | 6.33176 | None | None |
| qual-pyoperon | PyOperon | completed | `((1.18996179103851318 * 0.42018157243728638) - (((((-0.20731978118419647) * x0) - (-0.25000000000000000)) + sin((0.68499976396560669 * x0))) + sin(((-0.97267776727676392) * x0))))` | 2.75813891298e-07 | yes | valid_no_source_divisors | 2.1792286220006645 | 100.5771524090087 | 79.661401 | None | None |
| qual-rational-control | GenetikRationalControl | completed | `((0.29999999999999999 + (0.20000000000000001 * x0)) / (1.0 + (0.24999999999999994 * x0)))` | 0 | yes | valid | None | 0.15884475398343056 | 0.233641 | None | None |

## Public prediction agreement

All available models were parsed independently and compared against the adapter’s public prediction vector at absolute and relative tolerances 2e-7. The rational control uses its public-model prediction field.

| Run ID | Check | Rows compared | Mismatches | Maximum absolute difference |
|---|---|---:|---:|---:|
| qual-genetik | match | 17 | 0 | 0.0 |
| qual-pysr | missing_vector | None | None | None |
| qual-pyoperon | match | 17 | 0 | 7.889051545362236e-08 |
| qual-rational-control | match | 17 | 0 | 0.0 |
