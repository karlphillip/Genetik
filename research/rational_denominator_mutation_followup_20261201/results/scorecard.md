# Rational denominator mutation screen

The frozen score is held-out RMSE divided by `max(1, training-target RMS)`. Recovery threshold: `<= 1e-6`. Search CPU reports both executable CPU and bounded charged CPU including supervisor allowance.

## Search outcomes

| Task | Seed | Arm | Equation | Normalized RMSE | Recovered | Process status | Domain divisor assessment | Search CPU s | Charged CPU s | Candidates | Fitting work | Proposal generated / validated / rejected |
|---|---:|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| task_A | 77201 | ordinary_lm | `((sin(3.0798049609938758) * ((x0 * x0) - (-7.9999999999882307))) - (sin(x0) - (1.2202991979051074 * x0)))` | 0.0249570888 | False | completed | certified_no_zero_divisors | 0.015894 | None | 48 | 551 | 0 / 0 / 0 |
| task_A | 77201 | proposal_lm | `0.50519961756907905` | 0.184117139 | False | completed | certified_no_zero_divisors | 0.009042 | None | 48 | 326 | 6 / 5 / 1 |
| task_A | 77202 | ordinary_lm | `0.50519961774360544` | 0.184117139 | False | completed | certified_no_zero_divisors | 0.013475 | None | 48 | 470 | 0 / 0 / 0 |
| task_A | 77202 | proposal_lm | `0.50519961773883815` | 0.184117139 | False | completed | certified_no_zero_divisors | 0.012088 | None | 48 | 391 | 11 / 3 / 8 |
| task_A | 77203 | ordinary_lm | `((((((-0.13902228887283652) * (-4.4927342923263343)) + (-5.6999257971094428)) - (x0 + (x0 + sin(4.2777710483778684)))) / sin(sin((2.3270836391099365 / 0.50519961775566946)))) / (7.6507112657208491 + x0))` | 0.136443151 | False | completed | not_certified_divisor_may_vanish | 0.008735 | None | 48 | 361 | 0 / 0 / 0 |
| task_A | 77203 | proposal_lm | `((sin(0.31761323977875711) * (x0 - (-1.5992842000913989))) - ((sin(x0) * x0) / (sin((x0 + (-2.695564984789014))) / (((-0.044072770749377134) * sin(((-6.509961660533512) - x0))) + 0.0096787551016760138))))` | 0.000601228111 | False | completed | not_certified_divisor_may_vanish | 0.019834 | None | 48 | 532 | 2 / 2 / 0 |
| task_A | 77204 | ordinary_lm | `((sin(x0) * 0.34621629605161175) + 0.51248516856157833)` | 0.0160295596 | False | completed | certified_no_zero_divisors | 0.015073 | None | 48 | 541 | 0 / 0 / 0 |
| task_A | 77204 | proposal_lm | `((x0 + 0.50915626721658691) - sin(x0))` | 0.13006665 | False | completed | certified_no_zero_divisors | 0.015336 | None | 48 | 507 | 3 / 2 / 1 |
| task_B | 77201 | ordinary_lm | `((0.57964770367312002 - ((sin(x0) / 7.9999999624425104) / x0)) + x0)` | 0.120915224 | False | completed | not_certified_divisor_may_vanish | 0.010969 | None | 48 | 535 | 0 / 0 / 0 |
| task_B | 77201 | proposal_lm | `(0.46137429042063699 + x0)` | 0.119504925 | False | completed | certified_no_zero_divisors | 0.007976 | None | 48 | 430 | 4 / 3 / 1 |
| task_B | 77202 | ordinary_lm | `((0.2816546192107045 * sin(x0)) * ((x0 - (-4.7662356470514728)) + (x0 + x0)))` | 0.325788211 | False | completed | certified_no_zero_divisors | 0.008473 | None | 48 | 279 | 0 / 0 / 0 |
| task_B | 77202 | proposal_lm | `(x0 * (x0 + 1.2357279669648937))` | 0.362293535 | False | completed | certified_no_zero_divisors | 0.009332 | None | 48 | 297 | 6 / 1 / 5 |
| task_B | 77203 | ordinary_lm | `(0.46137429042562605 + x0)` | 0.119504925 | False | completed | certified_no_zero_divisors | 0.007784 | None | 48 | 414 | 0 / 0 / 0 |
| task_B | 77203 | proposal_lm | `sin((0.47341008646638227 + x0))` | 0.245304422 | False | completed | certified_no_zero_divisors | 0.026852 | None | 48 | 765 | 5 / 3 / 2 |
| task_B | 77204 | ordinary_lm | `(((sin(x0) * 0.21920731197844959) + 0.46598714661685481) + x0)` | 0.0487711344 | False | completed | certified_no_zero_divisors | 0.008249 | None | 48 | 336 | 0 / 0 / 0 |
| task_B | 77204 | proposal_lm | `(0.46137429051525397 + x0)` | 0.119504925 | False | completed | certified_no_zero_divisors | 0.010058 | None | 48 | 418 | 3 / 2 / 1 |

## Paired results

| Task | Ordinary recoveries | Proposal recoveries | Proposal better / tied / worse | Incomplete pairs | Charged CPU ordinary / proposal | Fitting work ordinary / proposal |
|---|---:|---:|---:|---:|---:|---:|
| task_A | 0/4 | 0/4 | 1 / 1 / 2 | 0 | 0.053177 / 0.0563 | 1923 / 1756 |
| task_B | 0/4 | 0/4 | 1 / 0 / 3 | 0 | 0.035475 / 0.054218 | 1564 / 1910 |

## Rational fitter controls

These are separate deterministic controls and were excluded from the genetic populations.

| Task | Equation | Normalized RMSE | Recovered | Whole-domain status | CPU s | Fitting work | Public predictions agree with equation |
|---|---|---:|---:|---|---:|---:|---|

## Interpretation

Proposal winner ancestry was not observable in the existing scalar candidate API, so selected-winner lineage is reported unavailable. Proposal generation and structural validation counts are measured. Interval analysis certifies only when all original expression divisors exclude zero on closed `[-1,1]`; an unresolved interval is not evidence that a pole exists.
