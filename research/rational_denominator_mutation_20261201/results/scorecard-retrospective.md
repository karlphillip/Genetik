# Rational denominator mutation screen

The frozen score is held-out RMSE divided by `max(1, training-target RMS)`. Recovery threshold: `<= 1e-6`. Search CPU reports both executable CPU and bounded charged CPU including supervisor allowance.

## Search outcomes

| Task | Seed | Arm | Equation | Normalized RMSE | Recovered | Process status | Domain divisor assessment | Search CPU s | Charged CPU s | Candidates | Fitting work | Proposal generated / validated / rejected |
|---|---:|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| task_A | 77101 | ordinary_lm | `0.48113836768771462` | 0.118045265 | False | completed | certified_no_zero_divisors | 0.006699 | 3.091949 | 48 | 251 | 0 / 0 / 0 |
| task_A | 77101 | proposal_lm | `((sin(x0) / x0) * 0.5085193801649005)` | 0.12031776 | False | completed | not_certified_divisor_may_vanish | 0.005796 | 3.090487 | 48 | 244 | 4 / 3 / 1 |
| task_A | 77102 | ordinary_lm | `(sin(2.6439443401727187) - ((-0.0024439920687122181) / x0))` | 0.117458149 | False | completed | not_certified_divisor_may_vanish | 0.008111 | 3.0902060000000002 | 48 | 427 | 0 / 0 / 0 |
| task_A | 77102 | proposal_lm | `(sin(2.6439443401727187) - ((-0.0024439920687122181) / x0))` | 0.117458149 | False | completed | not_certified_divisor_may_vanish | 0.007049 | 3.090768 | 48 | 295 | 4 / 3 / 1 |
| task_A | 77103 | ordinary_lm | `(((4.6980639379280049 + x0) + x0) * sin(0.10369947227804814))` | 0.0123813432 | False | completed | certified_no_zero_divisors | 0.011101 | 3.093194 | 48 | 360 | 0 / 0 / 0 |
| task_A | 77103 | proposal_lm | `((((sin(3.2714959945284701) * sin(x0)) - ((x0 - x0) + (x0 * (-1.324098354700473)))) - (-0.48651490675791159)) - x0)` | 0.0128927151 | False | completed | certified_no_zero_divisors | 0.008337 | 3.092324 | 48 | 352 | 4 / 4 / 0 |
| task_A | 77104 | ordinary_lm | `0.48113836756126555` | 0.118045265 | False | completed | certified_no_zero_divisors | 0.010245 | 3.09636 | 48 | 508 | 0 / 0 / 0 |
| task_A | 77104 | proposal_lm | `0.48113836755436779` | 0.118045265 | False | completed | certified_no_zero_divisors | 0.010516 | 3.098339 | 48 | 620 | 1 / 1 / 0 |
| task_B | 77101 | ordinary_lm | `(x0 - (-0.46562316294751666))` | 0.182659081 | False | completed | certified_no_zero_divisors | 0.010169 | 3.093895 | 48 | 392 | 0 / 0 / 0 |
| task_B | 77101 | proposal_lm | `(x0 - (-0.46562316294751666))` | 0.182659081 | False | completed | certified_no_zero_divisors | 0.012283 | 3.095332 | 48 | 490 | 3 / 3 / 0 |
| task_B | 77102 | ordinary_lm | `sin((x0 + x0))` | 0.490069064 | False | completed | certified_no_zero_divisors | 0.003937 | 3.088286 | 48 | 202 | 0 / 0 / 0 |
| task_B | 77102 | proposal_lm | `x0` | 0.508593943 | False | completed | certified_no_zero_divisors | 0.007544 | 3.09108 | 48 | 321 | 2 / 2 / 0 |
| task_B | 77103 | ordinary_lm | `(((-0.36165879274371504) - x0) * (-1.3088122824809481))` | 0.0571111085 | False | completed | certified_no_zero_divisors | 0.01276 | 3.097377 | 48 | 366 | 0 / 0 / 0 |
| task_B | 77103 | proposal_lm | `(x0 - (-0.46562316301476109))` | 0.182659081 | False | completed | certified_no_zero_divisors | 0.008743 | 3.095321 | 48 | 428 | 4 / 4 / 0 |
| task_B | 77104 | ordinary_lm | `(0.46562316294717671 + x0)` | 0.182659081 | False | completed | certified_no_zero_divisors | 0.013173 | 3.095327 | 48 | 507 | 0 / 0 / 0 |
| task_B | 77104 | proposal_lm | `(0.4656231629478122 + x0)` | 0.182659081 | False | completed | certified_no_zero_divisors | 0.016009 | 3.097891 | 48 | 618 | 3 / 3 / 0 |

## Paired results

| Task | Ordinary recoveries | Proposal recoveries | Proposal better / tied / worse | Incomplete pairs | Charged CPU ordinary / proposal | Fitting work ordinary / proposal |
|---|---:|---:|---:|---:|---:|---:|
| task_A | 0/4 | 0/4 | 0 / 2 / 2 | 0 | 12.3717 / 12.3719 | 1546 / 1511 |
| task_B | 0/4 | 0/4 | 0 / 2 / 2 | 0 | 12.3749 / 12.3796 | 1467 / 1857 |

## Rational fitter controls

These are separate deterministic controls and were excluded from the genetic populations.

| Task | Equation | Normalized RMSE | Recovered | Whole-domain status | CPU s | Fitting work | Public predictions agree with equation |
|---|---|---:|---:|---|---:|---:|---|
| task_A | `((0.5 + (0.29999999999999999 * x0)) / (1.0 + (0.19999999999999996 * x0)))` | 1.75541673e-17 | True | valid | 0.003991 | 9 | True |
| task_B | `((0.49965388871751409 + (1.4987725808696333 * x0)) / ((1.0 + ((-0.025326493412547162) * x0)) + (0.27028952003343093 * powi(x0,2))))` | 0.00184121221 | False | valid | 0.003983 | 9 | True |

## Interpretation

Proposal winner ancestry was not observable in the existing scalar candidate API, so selected-winner lineage is reported unavailable. Proposal generation and structural validation counts are measured. Interval analysis certifies only when all original expression divisors exclude zero on closed `[-1,1]`; an unresolved interval is not evidence that a pole exists.

## Recommendation

Keep the mutation as an opt-in, disabled-by-default research option, but do not promote it as a useful search operator from this evidence. It produced 23 grammar/limit-valid proposals, but lineage is unavailable and neither task had a proposal-arm recovery or a better paired final score. A follow-up should first expose proposal ancestry and compare on another family before deciding whether to retain it beyond experimental use.
