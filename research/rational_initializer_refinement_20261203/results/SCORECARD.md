# Four-search scorecard

Held-out error is independently recomputed RMSE / max(1, training-target RMS); recovery threshold is <= 1e-6. Degrees are those of the offered equation after rational cancellation; original source divisors are checked separately.

| Task | refineWithLM | Initializer status / detail | Initializer work | Offered degrees (num/den) | Offered held-out NRMSE | Winner held-out NRMSE | Search improved initializer (train / held-out) | Recovery | Candidate evals | Fit-loss attempts | Search LM objective/Jacobian/math ops | Init CPU / total executable CPU s |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---|---:|
| A | refine_off | resource_limit / design operation allowance | 3689 | 2/1 | 1.49468349e-16 | 1.49468349e-16 | False / False | True | 120 | 1587 | 1570/711/984959 | 0.006627 / 0.486327 |
| A | refine_on | resource_limit / prediction evaluation allowance | 3800 | 2/0 | 0.0133714865 | 0.0133714865 | False / False | False | 120 | 2269 | 2246/981/1337526 | 0.003987 / 0.670661 |
| B | refine_off | resource_limit / design operation allowance | 3689 | 2/1 | 0.0205032256 | 0.0205032256 | False / False | False | 120 | 1337 | 1314/597/699934 | 0.007591 / 0.375585 |
| B | refine_on | resource_limit / prediction evaluation allowance | 3800 | 2/0 | 0.0456046803 | 0.0456046803 | False / False | False | 120 | 1609 | 1583/669/858125 | 0.004573 / 0.435559 |

## Frozen equations

### Task A / refine_off

Offered: `(((0.80000000000000004 + ((-0.29999999999999971) * x0)) + (0.19999999999999976 * powi(x0,2))) / (1.0 + (0.25000000000000033 * x0)))`

Winner: `(((0.80000000000000004 + ((-0.29999999999999971) * x0)) + (0.19999999999999976 * powi(x0,2))) / (1.0 + (0.25000000000000033 * x0)))`

Original source-divisor check: [{'valid': True, 'minimum_absolute_value': 0.7499999999999997, 'reason': 'no source-divisor zero on closed [-1,1]'}]

### Task A / refine_on

Offered: `(((0.79788122583526444 + ((-0.55452831148566029) * x0)) + (0.34459113020973392 * powi(x0,2))) / 1.0)`

Winner: `(((0.79788122583526444 + ((-0.55452831148566029) * x0)) + (0.34459113020973392 * powi(x0,2))) / 1.0)`

Original source-divisor check: [{'valid': True, 'minimum_absolute_value': 1.0, 'reason': 'no source-divisor zero on closed [-1,1]'}]

### Task B / refine_off

Offered: `(((0.81887751022240785 + (0.44269105659474778 * x0)) + (0.06566810128195788 * powi(x0,2))) / (1.0 + (0.730462449749815 * x0)))`

Winner: `(((0.81887751022240785 + (0.44269105659474778 * x0)) + (0.06566810128195788 * powi(x0,2))) / (1.0 + (0.730462449749815 * x0)))`

Original source-divisor check: [{'valid': True, 'minimum_absolute_value': 0.269537550250185, 'reason': 'no source-divisor zero on closed [-1,1]'}]

### Task B / refine_on

Offered: `(((0.79788122583526444 + ((-0.30100243915924974) * x0)) + (0.34459113020973392 * powi(x0,2))) / 1.0)`

Winner: `((0.79788122583526444 + ((-0.30100243915924974) * x0)) + (0.34459113020973392 * powi(x0,2)))`

Original source-divisor check: [{'valid': True, 'minimum_absolute_value': 1.0, 'reason': 'no source-divisor zero on closed [-1,1]'}]
