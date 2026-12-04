# Synthetic three-framework path qualification

No target data or target execution is part of this package. Process status and equation availability are separate fields.

| Run ID | Framework | Process status | Equation | NRMSE | Recovery | Domain | Startup s | Elapsed s | Process-tree CPU s | Charged CPU s | Charged wall s |
|---|---|---|---|---:|---|---|---:|---:|---:|---:|---:|
| qual-genetik | Genetik | completed | `((sin(((-1.0999999999999999) * x0)) / (-2.2222222222222219)) + 0.25)` | 1.55158384578e-17 | yes | valid | 0.00046004308335614207 | 0.15791444201022387 | 82.613013 | None | None |
| qual-pysr-full-duration | PySR | timed_out | `(sin(x0 + (x0 * 0.100000001127987)) * (((1.077195889812703 * x0) * (sin(x0 / -0.23893512184641713) * 2.311847449080399e-11)) + 0.4499999988701012)) + ((x0 * 7.572138720671257e-10) - -0.25)` | 2.516688708e-12 | yes | valid | None | 120.02210017293692 | 6.037117 | None | None |
| qual-pyoperon | PyOperon | completed | `((1.18996179103851318 * 0.42018157243728638) - (((((-0.20731978118419647) * x0) - (-0.25000000000000000)) + sin((0.68499976396560669 * x0))) + sin(((-0.97267776727676392) * x0))))` | 2.75813891298e-07 | yes | valid_no_source_divisors | 2.1115227340487763 | 0.16119981103111058 | 0.23044699999999999 | None | None |
| qual-rational-control | GenetikRationalControl | completed | `((0.29999999999999999 + (0.20000000000000001 * x0)) / (1.0 + (0.24999999999999994 * x0)))` | 0 | yes | valid | None | 0.18742961797397584 | 0.237076 | None | None |

## Public prediction agreement

All available models were parsed independently and compared against the adapter’s public prediction vector at absolute and relative tolerances 2e-7. The rational control uses its public-model prediction field.

| Run ID | Check | Rows compared | Mismatches | Maximum absolute difference |
|---|---|---:|---:|---:|
| qual-genetik | match | 17 | 0 | 0.0 |
| qual-pysr-full-duration | match | 17 | 0 | 0.0 |
| qual-pyoperon | match | 17 | 0 | 7.889051545362236e-08 |
| qual-rational-control | match | 17 | 0 | 0.0 |
