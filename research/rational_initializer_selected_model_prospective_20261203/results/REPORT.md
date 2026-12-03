# Prospective rational-initializer comparison

Base SHA: `50abb468c340b9ee8873f94ddfb3ef548281ace0`. Protocol frozen at `2026-12-03T17:01:46+00:00` before target execution.
The authorized campaign was 16 target searches: two tasks, four paired seeds per task, two arms. All 16 run IDs were launched once by the frozen bounded runner; all 16 produced a receipt and model output. No target launch was retried.

The earlier invalidated 26-search study remains preserved in its prior worktree and ledger, with its closure note. It is not included in this scorecard.

## Protocol and qualification

The pinned synthetic-only launcher, approved 31-row fixture, and existing write-once 3,800-unit budget lock were hash-verified before target CSVs were staged. The current binary reproduced the qualified synthetic result: initializer `resource_limit` / `design operation allowance`, 3,689 initializer work units, admitted fitted model, and a reduced denominator still dependent on `x`. The alternate-fixture rejection regression passed.

Training used `x_i=-1+2*i/30`, 31 rows; held-out inputs were `x_j=-1+2*(j+0.5)/32`, 32 disjoint rows. Each call used the same binary and same 3,800 initializer work cap, 120 search candidate evaluations, 3,000 training-loss attempts, one reserved initializer slot, arithmetic +, −, ×, ÷, `sin`, and `powi`, continuous constants in [-8,8], and ordinary LM. Each invocation had one CPU, a 30-second CPU limit, and 60-second wall limit.

The mean arm called the same rational fitter once and charged it, retained its selected model for audit, and offered the training-target mean divided by 1. The selected arm called the same fitter once and offered its selected model. The adapter captured the fitted model, offered expression, admission result, and final winner. Search and fitting received training rows only. Held-out scoring began after the 16 winners were frozen.

## Targets

- **A, pole-free rational:** `(0.71 - 0.23*x + 0.17*x^2) / (1.65 + 0.28*x - 0.11*x^2)` on closed [-1,1]. Its denominator minimum is 1.26.
- **B, rational plus sine:** `(0.42 + 0.13*x - 0.07*x^2) / (1.8 + 0.18*x + 0.12*x^2) + 0.29*sin(1.35*x + 0.2)` on closed [-1,1]. The rational denominator minimum is 1.7325.

## Fitted rational models

Both arms selected the same training-only rational fit for each task on all four seeds. All 16 fitter calls stopped at `ResourceLimit` with detail `design operation allowance` and charged 3,689 initializer work units. Every offered expression was admitted.

| Task | Fitter-selected equation | Reduced denominator | Depends on x after cancellation? | Original-divisor domain result |
|---|---|---|---|---|
| A | `(((0.42953730278762253 + ((-0.096944162680373133) * x0)) + (0.11813997981837884 * powi(x0,2))) / (1.0 + (0.26661504140229381 * x0)))` | `26661504140229381*x0/100000000000000000 + 1` | True | valid_proven |
| B | `(((0.28205151252942878 + (0.18660424912480034 * x0)) + ((-0.36812754224069355) * powi(x0,2))) / (1.0 + ((-0.79126698887640423) * x0)))` | `1 - 79126698887640423*x0/100000000000000000` | True | valid_proven |

The denominator classification used exact rational arithmetic on the printed decimal coefficients after cancellation. Domain status checks each original source divisor over the full closed interval using the assessor's interval proof; both fitted models are `valid_proven`.

## Paired held-out results

Metric: held-out RMSE divided by `max(1, training-target RMS)`. Recovery threshold: <= 1e-6. A paired tie is an absolute score difference <= 1e-12. Delta is selected-arm final error minus mean-arm final error.

| Task | Seed | Mean final NRMSE | Selected final NRMSE | Selected − mean | Pair | Mean recovered | Selected recovered |
|---|---:|---:|---:|---:|---|---|---|
| A | 202612131 | 0.0435736595057 | 0.000656511633386 | -0.0429171478723 | selected_better | False | False |
| A | 202612132 | 0.149726174772 | 0.000656511633386 | -0.149069663138 | selected_better | False | False |
| A | 202612133 | 0.0178804743218 | 0.000656511633386 | -0.0172239626884 | selected_better | False | False |
| A | 202612134 | 0.149726174771 | 0.000656511633386 | -0.149069663137 | selected_better | False | False |
| B | 202612141 | 0.215431927086 | 0.00920130204662 | -0.20623062504 | selected_better | False | False |
| B | 202612142 | 0.0128800550181 | 0.00920130204662 | -0.00367875297145 | selected_better | False | False |
| B | 202612143 | 0.215431927088 | 0.00920130204662 | -0.206230625041 | selected_better | False | False |
| B | 202612144 | 0.215431927086 | 0.00920130204662 | -0.206230625039 | selected_better | False | False |

The selected initializer improved the final held-out score in 4/4 pairs on A and 4/4 on B; there were no ties, losses, or incomplete pairs. Neither arm recovered either target at the 1e-6 threshold: 0/4 on each task in each arm.

## Offered seed to winner

Each row below gives offered-seed NRMSE -> final-winner NRMSE and the difference (winner minus offered). Full equations and per-run work/time counters are in [`scorecard.csv`](scorecard.csv). `selected` winners equal the fitter-selected equation for all seeds; `mean` offered seeds are the task-specific training mean divided by 1.

| Task | Seed | Arm | Offered NRMSE | Winner NRMSE | Change | Offered admitted | Winner equation |
|---|---:|---|---:|---:|---:|---|---|
| A | 202612131 | mean | 0.149726174771 | 0.0435736595057 | -0.106152515265 | True | `((2.804385023851963 - x0) / (x0 - (-5.8603632052976824)))` |
| A | 202612131 | selected | 0.000656511633386 | 0.000656511633386 | 0 | True | `(((0.42953730278762253 + ((-0.096944162680373133) * x0)) + (0.11813997981837884 * powi(x0,2))) / (1.0 + (0.26661504140229381 * x0)))` |
| A | 202612132 | selected | 0.000656511633386 | 0.000656511633386 | 0 | True | `(((0.42953730278762253 + ((-0.096944162680373133) * x0)) + (0.11813997981837884 * powi(x0,2))) / (1.0 + (0.26661504140229381 * x0)))` |
| A | 202612132 | mean | 0.149726174771 | 0.149726174772 | 9.73415792416e-13 | True | `0.49456958220945696` |
| A | 202612133 | mean | 0.149726174771 | 0.0178804743218 | -0.131845700449 | True | `(1.3486860491044943 + sin((sin(sin((-5.2885694816636661))) * ((-1.5917437888570825) - sin(x0)))))` |
| A | 202612133 | selected | 0.000656511633386 | 0.000656511633386 | 0 | True | `(((0.42953730278762253 + ((-0.096944162680373133) * x0)) + (0.11813997981837884 * powi(x0,2))) / (1.0 + (0.26661504140229381 * x0)))` |
| A | 202612134 | selected | 0.000656511633386 | 0.000656511633386 | 0 | True | `(((0.42953730278762253 + ((-0.096944162680373133) * x0)) + (0.11813997981837884 * powi(x0,2))) / (1.0 + (0.26661504140229381 * x0)))` |
| A | 202612134 | mean | 0.149726174771 | 0.149726174771 | -8.02136135292e-14 | True | `0.49456958217340619` |
| B | 202612141 | mean | 0.215431927086 | 0.215431927086 | 3.20743431814e-13 | True | `0.2537207637693914` |
| B | 202612141 | selected | 0.00920130204662 | 0.00920130204662 | 0 | True | `(((0.28205151252942878 + (0.18660424912480034 * x0)) + ((-0.36812754224069355) * powi(x0,2))) / (1.0 + ((-0.79126698887640423) * x0)))` |
| B | 202612142 | selected | 0.00920130204662 | 0.00920130204662 | 0 | True | `(((0.28205151252942878 + (0.18660424912480034 * x0)) + ((-0.36812754224069355) * powi(x0,2))) / (1.0 + ((-0.79126698887640423) * x0)))` |
| B | 202612142 | mean | 0.215431927086 | 0.0128800550181 | -0.202551872068 | True | `((-0.43069696316611183) + sin((0.80651388127086254 + (x0 / 1.8363189067419565))))` |
| B | 202612143 | mean | 0.215431927086 | 0.215431927088 | 1.61781699148e-12 | True | `0.25372076364331764` |
| B | 202612143 | selected | 0.00920130204662 | 0.00920130204662 | 0 | True | `(((0.28205151252942878 + (0.18660424912480034 * x0)) + ((-0.36812754224069355) * powi(x0,2))) / (1.0 + ((-0.79126698887640423) * x0)))` |
| B | 202612144 | selected | 0.00920130204662 | 0.00920130204662 | 0 | True | `(((0.28205151252942878 + (0.18660424912480034 * x0)) + ((-0.36812754224069355) * powi(x0,2))) / (1.0 + ((-0.79126698887640423) * x0)))` |
| B | 202612144 | mean | 0.215431927086 | 0.215431927086 | -4.16333634234e-15 | True | `0.25372076380097008` |

## Work and CPU

The CSV reports per invocation: initializer work units and CPU, fitting-loss attempts, LM objective/Jacobian/math-operation counters, candidate evaluations, search loss/row attempts, search CPU, total executable CPU, and bounded charged CPU/wall time. The 3,689-unit initializer charge was identical across all arms. Aggregated by task/arm:

| Task | Arm | Initializer work units | Fitting loss attempts | LM objective evals | LM Jacobians | LM math ops | Search loss attempts | Initializer CPU s | Search CPU s | Total CPU s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | mean | 14756 | 3752 | 3685 | 1649 | 1566977 | 3752 | 0.029412 | 0.797683 | 0.828198 |
| A | selected | 14756 | 3121 | 3047 | 1431 | 1961719 | 3121 | 0.031827 | 0.917335 | 0.949162 |
| B | mean | 14756 | 3534 | 3462 | 1541 | 1079163 | 3534 | 0.026759 | 0.573835 | 0.600808 |
| B | selected | 14756 | 3405 | 3345 | 1545 | 1776740 | 3405 | 0.029434 | 0.796457 | 0.825891 |

Search candidate evaluations were 120 per run. These figures keep initializer work separate from search work. End-to-end bounded charges, including supervisor overhead, are retained per run in the scorecard and receipts.

## Evidence and verification

The read-only `source/verify_evidence.py` checks the frozen protocol and artifact hashes, checks all 16 winner outputs against their receipts, independently recomputes offered and final model scores from saved rows, and recomputes paired decisions from those scores. The earlier closure note and ledger are pinned by hash and remain in the separate closed-study worktree.
