# Rational denominator mutation screen

The frozen score is held-out RMSE divided by `max(1, training-target RMS)`. Recovery threshold: `<= 1e-6`. Search CPU reports both executable CPU and bounded charged CPU including supervisor allowance.

## Search outcomes

| Task | Seed | Arm | Equation | Normalized RMSE | Recovered | Process status | Domain divisor assessment | Search CPU s | Charged CPU s | Candidates | Fitting work | Proposal generated / validated / rejected |
|---|---:|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| task_A | 77201 | ordinary_lm | `((sin(3.0798049609938758) * ((x0 * x0) - (-7.9999999999882307))) - (sin(x0) - (1.2202991979051074 * x0)))` | 0.0249570888 | False | completed | certified_no_zero_divisors | 0.015894 | 3.102559 | 48 | 551 | 0 / 0 / 0 |
| task_A | 77201 | proposal_lm | `0.50519961756907905` | 0.184117139 | False | completed | certified_no_zero_divisors | 0.009042 | 3.093535 | 48 | 326 | 6 / 5 / 1 |
| task_A | 77202 | ordinary_lm | `0.50519961774360544` | 0.184117139 | False | completed | certified_no_zero_divisors | 0.013475 | 3.10167 | 48 | 470 | 0 / 0 / 0 |
| task_A | 77202 | proposal_lm | `0.50519961773883815` | 0.184117139 | False | completed | certified_no_zero_divisors | 0.012088 | 3.097023 | 48 | 391 | 11 / 3 / 8 |
| task_A | 77203 | ordinary_lm | `((((((-0.13902228887283652) * (-4.4927342923263343)) + (-5.6999257971094428)) - (x0 + (x0 + sin(4.2777710483778684)))) / sin(sin((2.3270836391099365 / 0.50519961775566946)))) / (7.6507112657208491 + x0))` | 0.136443151 | False | completed | not_certified_divisor_may_vanish | 0.008735 | 3.095701 | 48 | 361 | 0 / 0 / 0 |
| task_A | 77203 | proposal_lm | `((sin(0.31761323977875711) * (x0 - (-1.5992842000913989))) - ((sin(x0) * x0) / (sin((x0 + (-2.695564984789014))) / (((-0.044072770749377134) * sin(((-6.509961660533512) - x0))) + 0.0096787551016760138))))` | 0.000601228111 | False | completed | not_certified_divisor_may_vanish | 0.019834 | 3.102507 | 48 | 532 | 2 / 2 / 0 |
| task_A | 77204 | ordinary_lm | `((sin(x0) * 0.34621629605161175) + 0.51248516856157833)` | 0.0160295596 | False | completed | certified_no_zero_divisors | 0.015073 | 3.100335 | 48 | 541 | 0 / 0 / 0 |
| task_A | 77204 | proposal_lm | `((x0 + 0.50915626721658691) - sin(x0))` | 0.13006665 | False | completed | certified_no_zero_divisors | 0.015336 | 3.101617 | 48 | 507 | 3 / 2 / 1 |
| task_B | 77201 | ordinary_lm | `((0.57964770367312002 - ((sin(x0) / 7.9999999624425104) / x0)) + x0)` | 0.120915224 | False | completed | not_certified_divisor_may_vanish | 0.010969 | 3.095545 | 48 | 535 | 0 / 0 / 0 |
| task_B | 77201 | proposal_lm | `(0.46137429042063699 + x0)` | 0.119504925 | False | completed | certified_no_zero_divisors | 0.007976 | 3.094802 | 48 | 430 | 4 / 3 / 1 |
| task_B | 77202 | ordinary_lm | `((0.2816546192107045 * sin(x0)) * ((x0 - (-4.7662356470514728)) + (x0 + x0)))` | 0.325788211 | False | completed | certified_no_zero_divisors | 0.008473 | 3.095241 | 48 | 279 | 0 / 0 / 0 |
| task_B | 77202 | proposal_lm | `(x0 * (x0 + 1.2357279669648937))` | 0.362293535 | False | completed | certified_no_zero_divisors | 0.009332 | 3.095634 | 48 | 297 | 6 / 1 / 5 |
| task_B | 77203 | ordinary_lm | `(0.46137429042562605 + x0)` | 0.119504925 | False | completed | certified_no_zero_divisors | 0.007784 | 3.096247 | 48 | 414 | 0 / 0 / 0 |
| task_B | 77203 | proposal_lm | `sin((0.47341008646638227 + x0))` | 0.245304422 | False | completed | certified_no_zero_divisors | 0.026852 | 3.113214 | 48 | 765 | 5 / 3 / 2 |
| task_B | 77204 | ordinary_lm | `(((sin(x0) * 0.21920731197844959) + 0.46598714661685481) + x0)` | 0.0487711344 | False | completed | certified_no_zero_divisors | 0.008249 | 3.092639 | 48 | 336 | 0 / 0 / 0 |
| task_B | 77204 | proposal_lm | `(0.46137429051525397 + x0)` | 0.119504925 | False | completed | certified_no_zero_divisors | 0.010058 | 3.096637 | 48 | 418 | 3 / 2 / 1 |

## Paired results

| Task | Ordinary recoveries | Proposal recoveries | Proposal better / tied / worse | Incomplete pairs | Charged CPU ordinary / proposal | Fitting work ordinary / proposal |
|---|---:|---:|---:|---:|---:|---:|
| task_A | 0/4 | 0/4 | 1 / 1 / 2 | 0 | 12.4003 / 12.3947 | 1923 / 1756 |
| task_B | 0/4 | 0/4 | 1 / 0 / 3 | 0 | 12.3797 / 12.4003 | 1564 / 1910 |

## Rational fitter controls

These are separate deterministic controls and were excluded from the genetic populations.

| Task | Equation | Normalized RMSE | Recovered | Whole-domain status | Executable CPU s | Charged CPU s | Fitting work | Public predictions agree with equation |
|---|---|---:|---:|---|---:|---:|---:|---|
| task_A | `((0.5 + (0.25000000000000006 * x0)) / (1.0 + ((-0.1249999999999999) * x0)))` | 7.75171041e-17 | True | valid | 0.00252 | 3.087885 | 9 | True |
| task_B | `((0.49985876020296871 + (1.3590855984816752 * x0)) / ((1.0 + (0.0031318919348651201 * x0)) + (0.23964441248126866 * powi(x0,2))))` | 0.00123890968 | False | valid | 0.006383 | 3.092789 | 9 | True |

## Interpretation

The corrected proposal produced valid candidates: across the eight proposal searches, 40 were generated, 21 passed complete-offspring validation, and 19 were rejected. The proposal arm had 2 better, 1 tied, and 5 worse paired held-out errors. Neither search arm recovered a task at the `1e-6` threshold. Winner ancestry was not observable in the scalar candidate API, so the two lower proposal-arm scores cannot be attributed to proposal descendants.

The deterministic control recovered task A to threshold and missed task B. It remained outside the genetic population. `results/disabled-mode-compatibility.json` shows exact equality of the base and corrected disabled runs on equation, training MSE, candidate evaluations, fitting and LM counters, and stop reason.

The initial pinned verifier failed when freezing because an empty frozen-winners directory already existed. Scoring and later stages consequently failed for missing inputs. The pinned driver did not propagate child errors, so its receipt top-level statuses are misleading; preserved stderr and the additive correction record describe this. Retrospective verifier/scorer outputs read the already-frozen snapshots only. No searches or fits were repeated.

Interval analysis certifies whole-domain validity only when every original expression divisor excludes zero on closed `[-1,1]`; an unresolved interval is not evidence that a pole exists.
