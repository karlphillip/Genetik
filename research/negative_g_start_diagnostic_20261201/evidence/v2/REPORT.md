# Additive offline assessment for the fixed-tree diagnostic

This assessment adds mathematical and numerical checks to the frozen #89 package. It does not rerun or refit anything. The v1 fit outputs, receipts, process ledger, original assessor source, and historical assessor JSON remain untouched. The new assessor source and result are separately hashed in `SHA256SUMS` in this directory.

## Positive-`g` mathematical-target RMSE lower bound

The frozen positive-start comparator has `g = 2.6992236960807174`, hence `0 < g <= 8`. Its saved held-out rows at indices 0, 5, 10, and 15 have, respectively, `x = (-29, -9, 11, 31)/32`; consecutive selected points have spacing `h=5/8`. The assertions are performed using exact rational arithmetic on the saved decimal inputs and exact rational representations of the model's binary64 literals.

Let `q=e*f`, let `F` be the positive comparator's saved parameterized tree

```text
F = x - ((a+x)*(((b*c)*d)+x))/(((e*f)-x)*g)
```

and let `T=(3-2*x)/(4+x)`. Direct common-denominator algebra gives

```text
P = (x-q)(x+4)(F-T)
  = (x-q)(x^2+6*x-3) + (x+4)(x+a)(x+p)/g,  p=b*c*d.
```

The additive factorization above follows directly from the saved tree, since its numerator is `(x+a)(x+p)` and its source denominator is `g(q-x)`. The assessor checks the equality between the frozen expression tree and this factored expression at all four selected rows using exact rational arithmetic. The assertion is recorded in `outputs/additive-assessment.json`. This is a cubic polynomial with cubic coefficient exactly `1 + 1/g`. For a cubic with leading coefficient `c`, the third forward difference at spacing `h` is `6*c*h^3`, so here

```text
Delta^3 P = 6*(1+1/g)*(5/8)^3 >= 6*(9/8)*(125/512) = 3375/2048.
```

The exact saved positive model has `q = -56960055767391501172078904254693/5070602400912917605986812821504`. Exact interval evaluation gives `max_{[-1,1]} |(x-q)(x+4)| = 310153290841522093890328585380985/5070602400912917605986812821504` (about 61.17), which is at most 325.

Let `R` be the 16-row held-out RMSE against the mathematical target. Every pointwise error is at most `sqrt(16)*R=4R`. Thus each selected `|P_i| <= 325*4R=1300R`. The third-difference weights are `(-1,3,-3,1)`, whose absolute values sum to 8. Therefore `|Delta^3 P| <= 8*1300R=10400R`, and

```text
R >= (3375/2048)/10400 = 135/851968
  ~= 0.00015845665564903846.
```

This is an exact lower bound on RMSE measured against the mathematical `T`, not a claim about search performance. The task normalization is `max(1, training-target RMS)`; its denominator is 1 here, so the same value is a normalized-RMSE lower bound against `T`.

### Target-label rounding corrections

The mathematical-target bound is exactly `135/851968`. The correction depends on which saved labels are used to define pointwise RMSE, because each label set differs slightly from mathematical `T`:

- Treating the saved CSV decimals as exact rationals gives an RMSE-bound correction of `3.52358898364644046e-20` (approximately `3.52359e-20`).
- Converting the saved `x` and `y` labels to binary64 as the scorer does gives a correction of `1.19170111797507139e-19` (approximately `1.19170e-19`). The grid `x` values are exact dyadic values; the difference comes from the binary64 target labels.

For each convention, the assessor exactly computes the signed third-difference correction `sum_i w_i (x_i-q)(x_i+4)*(y_i-T(x_i))`, then divides its absolute value by 10400. The exact signed corrections, adjusted lower bounds, and rational inputs are in the additive JSON. These are separate corrections to the lower bound; the mathematical-target lower bound itself remains exactly `135/851968`.

The earlier `g +/- 1` training calculation remains only a local sensitivity check with the other literals fixed. It is separate from this global held-out mathematical lower-bound argument.

## Negative-model divisor and binary64 replay

For the frozen negative-start model, exact interval checks of the original source divisor report these separate minima on closed `[-1,1]`:

- `min |e*f-x| = 12.7346056073446139...`;
- `min |g*(e*f-x)| = 88.1734493275352378...`.

The exact fractions are preserved in the additive JSON. Keeping the two quantities separate makes the source-level denominator and the full division denominator explicit.

The saved negative model was independently rescored by evaluating binary64 rounding at every operation in its original expression tree. This gives normalized held-out RMSE `0.0204368360113987` (full binary64 value in JSON). The preserved historical assessor's exact-rational-expression-then-round method gives `0.020436836011398656`. Their difference is about `4.51e-17`; both preserve the same recovery decision. The historical JSON and output hash were not changed.

## Verification

Run `python3 research/negative_g_start_diagnostic_20261201/evidence/v2/source/additive_assess.py` to reproduce the additive result. Run `sha256sum -c research/negative_g_start_diagnostic_20261201/evidence/v2/SHA256SUMS` for the additive files, and run the original v1 package verifier and checksum checks against their frozen artifacts.
