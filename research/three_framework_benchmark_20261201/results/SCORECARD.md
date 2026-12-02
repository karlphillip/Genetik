# Three-framework symbolic search scorecard

Retrospective scores use the additive bounded offline assessor; the originally frozen symbolic assessor exhausted resources on a simplification case and produced no output. See the report for the distinction.

Native-prediction correction: the Genetik rational control uses the saved `public_model_predictions` field. All 96 training rows match the exported equation exactly (0 mismatches; maximum absolute difference 0). The mixed rational control has no exported model; its comparisons remain unavailable. This correction leaves all 19 held-out scores and paired outcomes unchanged.

Base: `ff1e91d45a9caf1a5826664d029cbf6f367cddb7`. Scores are computed from the frozen winner file.

Normalized error is held-out RMSE divided by `max(1, RMS(training targets))`; recovery is `<= 1e-6`. Expression size counts each terminal and each unary/binary node once. Whole-domain checks preserve source division nodes and certify polynomial divisor roots on closed `[-1,1]` where supported; unsupported source divisors remain uncertain.

## Search outcomes

| Task | Framework | Seed | Process status | Equation | Norm. RMSE | Recovered | Nodes | Domain | Startup s | Search/fit s | End-to-end CPU s | Wall s | Native work |
|---|---|---:|---|---|---:|:---:|---:|---|---:|---:|---:|---:|---|
| rational | Genetik | 98231 | completed; captured | `(sin(2.2917839769252093) - ((sin((x0 + (-1.482397516741585))) + x0) * ((((-0.1655326506218846) * x0) - sin(0.25484714653473806)) + sin((x0 / 3.1712570850051218)))))` | 0.000193507 | no | 21 | valid | 0.000272647 | 20.0266 | 17.72 | 20.0734 | 4593 candidates; 96327 loss attempts |
| rational | PySR | 98231 | completed; captured | `sin(((1.3330028718669766 - x0) * 0.7062354751286689) + 1.1479683231962996) * (sin(sin(sin(x0 * 0.2545732318854359))) + 0.5755136163813432)` | 0.000378394 | no | 17 | valid_no_divisors | 9.09685 | 80.5163 | 79.43 | 91.1103 | not exposed |
| rational | PyOperon | 98231 | completed; captured | `((((sin((0.27367344498634338 * x0)) - (-0.91964232921600342)) + (sin((0.84816485643386841 * x0)) - (-0.19432370364665985))) - 0.76387548446655273) + sin((sin((0.63101583719253540 * x0)) + (0.15051542222499847 + ((-1.33602356910705566) * x0)))))` | 4.05606e-05 | no | 27 | valid_no_divisors | 1.76766 | 20.0287 | 20.14 | 22.8039 | 53933 candidate-fitness evals; 506325 residual evals; 295651 Jacobian evals |
| rational | PySR | 98232 | completed; captured | `(0.5002537339555034 - (x0 * -0.4248339924916212)) - (((x0 - 0.001886891306394309) * (x0 - 0.001886891306394309)) * (0.039809149852391174 - (sin(x0) * -0.08979132703329168)))` | 0.000193286 | no | 20 | valid_no_divisors | 8.98734 | 77.5068 | 77.04 | 87.9255 | not exposed |
| rational | PyOperon | 98232 | completed; captured | `(((-0.12972894310951233) - (sin(sin(((0.69890302419662476 * x0) - 3.17550110816955566))) - sin(((-0.57398915290832520) * x0)))) + sin((2.41589593887329102 - (0.40216231346130371 * x0))))` | 3.21978e-05 | no | 21 | valid_no_divisors | 1.89634 | 20.0326 | 20.2 | 22.9969 | 60806 candidate-fitness evals; 626181 residual evals; 358762 Jacobian evals |
| rational | Genetik | 98232 | completed; captured | `(((((x0 - (-0.078765560809649235)) * (-0.55145384157716126)) + sin(((-5.8682929172200824) + (0.50468406940513277 * x0)))) * (sin((sin((0.38753244786986907 * x0)) * 2.4449418823477234)) - 0.93930038495663626)) + 0.83783942758348495)` | 1.53609e-05 | no | 24 | valid_no_divisors | 0.000277895 | 20.01 | 17.59 | 20.0413 | 4866 candidates; 100805 loss attempts |
| rational | PyOperon | 98233 | completed; captured | `(((sin((((-1.53346538543701172) * x0) - 0.86507874727249146)) * (((-0.05536131188273430) * x0) - (((-0.00070979364681989) * x0) + 0.10252980142831802))) + (((-0.67781651020050049) * x0) + 0.42167037725448608)) + ((0.95900952816009521 * x0) - (-0.00035613434738480)))` | 5.30945e-05 | no | 28 | valid_no_divisors | 1.89939 | 20.0296 | 20.2 | 23.017 | 52569 candidate-fitness evals; 514773 residual evals; 285658 Jacobian evals |
| rational | Genetik | 98233 | completed; captured | `((0.53106527356637967 * (sin(sin(((0.80128530454059244 * x0) + (-0.033004404920073914)))) + sin(sin((((-0.090896574237276304) * x0) * x0))))) + 0.51755093872459712)` | 2.97821e-05 | no | 19 | valid_no_divisors | 0.00028884 | 20.01 | 17.74 | 20.0255 | 7058 candidates; 111662 loss attempts |
| rational | PySR | 98233 | completed; captured | `0.4932254271220441 - ((0.5765285822814913 - ((sin(x0 + 0.1972411050811778) + 0.39739266874725687) - (((x0 * 0.003924903518426192) / (0.19784047315916045 / x0)) * sin(x0 + x0)))) / 2.3108293318027653)` | 0.000452263 | no | 25 | invalid | 8.92702 | 77.5764 | 77.13 | 87.9426 | not exposed |
| mixed | Genetik | 98231 | completed; captured | `(0.76076858081723908 * (((sin((1.1700913436872009 * x0)) - (-0.57796778566894635)) - sin(((-0.19856583118453999) + (x0 / 0.45227065345189515)))) - sin((sin(2.9290377651386654) + (x0 / (-0.44702129974856586))))))` | 3.55076e-06 | no | 23 | valid | 0.000351593 | 20.0098 | 17.76 | 20.0975 | 5002 candidates; 96710 loss attempts |
| mixed | PySR | 98231 | completed; captured | `(sin(sin((x0 * 0.9061226232124229) + -0.03680076446014846)) + 0.46738033415353525) + ((x0 * x0) * ((sin(x0 * x0) * (x0 + 0.1117255560894063)) * -0.024154406686450424))` | 0.000180533 | no | 24 | valid_no_divisors | 9.0483 | 80.6899 | 79.81 | 91.0674 | not exposed |
| mixed | PyOperon | 98231 | completed; captured | `(((sin(((1.01819336414337158 * x0) - 3.41041350364685059)) - 3.17887234687805176) - (((-4.32094335556030273) * x0) - sin((((-1.36392259597778320) * x0) - 2.95925211906433105)))) - ((((-1.78572857379913330) * x0) - 3.52510857582092285) - ((-5.56124544143676758) * x0)))` | 3.65887e-05 | no | 29 | valid_no_divisors | 1.77292 | 20.037 | 20.27 | 22.9416 | 59922 candidate-fitness evals; 515550 residual evals; 278050 Jacobian evals |
| mixed | PySR | 98232 | completed; captured | `((sin((x0 + -0.05338650814648547) * 0.77629810848892) * sin(x0)) / (x0 * 0.8577392574235273)) - -0.4794973213739309` | 0.000741124 | no | 15 | invalid | 8.91695 | 80.4052 | 79.39 | 90.6205 | not exposed |
| mixed | PyOperon | 98232 | completed; captured | `(sin((0.12287954986095428 - (0.93968719244003296 * x0))) + (sin((sin((0.74409210681915283 * x0)) - 0.31420347094535828)) + (((sin((1.15070664882659912 * x0)) - (-0.61696970462799072)) + (0.08527620881795883 * x0)) - (0.10581907629966736 * x0))))` | 1.63725e-05 | no | 29 | valid_no_divisors | 1.84327 | 20.0431 | 20.15 | 23.0125 | 48812 candidate-fitness evals; 514413 residual evals; 295227 Jacobian evals |
| mixed | Genetik | 98232 | completed; captured | `(((sin(((x0 + 1.6635176337232243) / (x0 - (-1.5258364520559689)))) / 0.50871385961936166) * sin((x0 + (-6.3187684864818676)))) - (x0 + (1.5128012522343335 / ((-3.070926157141221) + x0))))` | 0.000177662 | no | 23 | valid | 0.000833301 | 20.0021 | 17.63 | 20.0259 | 6101 candidates; 112814 loss attempts |
| mixed | PyOperon | 98233 | completed; captured | `(((sin((-5.87246370315551758)) * sin((1.55402004718780518 * x0))) - ((sin(sin((1.57926797866821289 * x0))) * sin(((-0.02182091958820820) * x0))) - ((0.55755376815795898 * x0) - (-0.43039068579673767)))) - sin((0.27285221219062805 * x0)))` | 8.70307e-05 | no | 29 | valid_no_divisors | 1.75759 | 20.0307 | 19.89 | 22.7664 | 54336 candidate-fitness evals; 548988 residual evals; 271010 Jacobian evals |
| mixed | Genetik | 98233 | completed; captured | `((sin(((x0 * 0.89461275556877307) + (-0.12727388709124299))) + 0.55922352379764517) * sin(((-4.8045705545756219) + sin((x0 + sin((x0 * (-0.45831898111600428))))))))` | 3.71149e-05 | no | 19 | valid_no_divisors | 0.000280711 | 20.0048 | 17.63 | 20.092 | 4829 candidates; 97069 loss attempts |
| mixed | PySR | 98233 | completed; captured | `((x0 * ((x0 * -0.005195624419671563) + -0.1891393487685735)) + 0.4783508336743806) + sin(((sin(x0 * -1.1589057647041505) * -0.10375921818702648) + (x0 * 0.9750482729066035)) + -0.04723674131310297)` | 0.000698232 | no | 23 | valid_no_divisors | 8.93944 | 78.1003 | 76.86 | 88.3746 | not exposed |

## Per-task framework totals

| Task | Framework | Usable models | Numerical recoveries | Structural exact proofs | Timeouts | Missing candidates | CPU s (sum) | Wall s (sum) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rational | Genetik | 3/3 | 0/3 | 0/3 | 0 | 0 | 53.05 | 60.1403 |
| rational | PySR | 3/3 | 0/3 | 0/3 | 0 | 0 | 233.6 | 266.978 |
| rational | PyOperon | 3/3 | 0/3 | 0/3 | 0 | 0 | 60.54 | 68.8179 |
| mixed | Genetik | 3/3 | 0/3 | 0/3 | 0 | 0 | 53.02 | 60.2154 |
| mixed | PySR | 3/3 | 0/3 | 0/3 | 0 | 0 | 236.06 | 270.062 |
| mixed | PyOperon | 3/3 | 0/3 | 0/3 | 0 | 0 | 60.31 | 68.7205 |

## Paired held-out comparisons

Pairwise search comparisons use the same task and seed. `Incomplete` counts pairs with a missing or unscorable normalized error.

| Task | Pair | Better | Tied | Worse | Incomplete |
|---|---|---:|---:|---:|---:|
| rational | Genetik vs PySR | 3 | 0 | 0 | 0 |
| rational | Genetik vs PyOperon | 2 | 0 | 1 | 0 |
| rational | PySR vs PyOperon | 0 | 0 | 3 | 0 |
| mixed | Genetik vs PySR | 3 | 0 | 0 | 0 |
| mixed | Genetik vs PyOperon | 2 | 0 | 1 | 0 |
| mixed | PySR vs PyOperon | 0 | 0 | 3 | 0 |

## Search versus standalone rational fitter

The fitter ran once per task, outside every evolutionary population.

| Task | Control equation | Control norm. RMSE | Control recovered | Search beating control | Ties | Worse | Incomplete |
|---|---|---:|:---:|---:|---:|---:|---:|
| rational | `((0.5 + (0.34999999999999992 * x0)) / ((1.0 + ((-0.15000000000000011) * x0)) + (0.20000000000000015 * powi(x0,2))))` | 6.39028e-17 | yes | 0 | 0 | 9 | 0 |
| mixed | `—` | — | no | 0 | 0 | 0 | 9 |

## Separate control cost

| Task | Equation | Norm. RMSE | Recovered | Process | CPU s | Wall s | Fitting loss attempts | LM objective/Jacobian |
|---|---|---:|:---:|---|---:|---:|---:|---|
| rational | `((0.5 + (0.34999999999999992 * x0)) / ((1.0 + ((-0.15000000000000011) * x0)) + (0.20000000000000015 * powi(x0,2))))` | 6.39028e-17 | yes | completed | 0.02 | 0.0812642 | 9 | 154/62 |
| mixed | `—` | — | no | completed | 0.02 | 0.0818723 | 8 | 590/253 |

Structural recovery means symbolic equality was proved while source-level divisors remained valid. Operator-family recognition is reported separately in the JSON assessment; held-out numerical recovery does not establish exact structure. A domain result of `uncertain` is retained where the assessor cannot certify all source-level restrictions.

The saved PyOperon native-vector mismatches remain: rational seed `98232`, training row 11 (zero-based; max difference `2.27165595e-7`), and mixed seed `98231`, rows 3, 4, 5, 8, 10, 18, 25, 28, 35, 38, 42, 44, 47, 53, 68, 73, 75, 82, 94 (max difference `5.65740820e-7`), under `rtol=2e-7`, `atol=2e-7`.
