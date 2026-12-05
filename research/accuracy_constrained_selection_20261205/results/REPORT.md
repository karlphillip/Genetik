# Accuracy-constrained equation selection

## Primary result

The strict selector (smallest source-domain-valid candidate with training normalized RMSE ≤ 1e-6) returned fewer nodes and retained held-out recovery relative to the ordinary lowest-training-loss selector in **5/8 planned pairs**: **4/4 on A** and **1/4 on B**. Lowest-training-loss recovered in 8/8. The strict selector returned a model in 7/8 and recovered in 7/8; B/202612714 had no strict qualifier. Two other B strict selections tied the lowest-loss node count, so they retained recovery without simplifying. The 0.01 selector returned 8/8 but recovered in 0/8.

Held-out error is RMSE divided by `max(1, training-target RMS)`; numerical recovery is ≤1e-6. All three selectors use the same already-scored public best-so-far/Pareto candidate set; selecting among them adds no fitting or prediction evaluations. Complexity is `Expression::nodeCount`, with every operator and terminal counted once and each signed literal counted as one terminal. Tie breaks are the frozen training-only rules in the study plan.

## Paired prospective scorecard

| Task | Seed | Lowest nodes / held-out NRMSE | Strict nodes / held-out NRMSE | Fewer nodes? | Strict recovers? | Paired result |
|---|---:|---:|---:|---:|---:|---|
| A | 202612701 | 27 / 5.12812414e-08 | 18 / 7.3428688e-07 | True | True | strict_smaller_and_recovered |
| A | 202612702 | 28 / 6.90155456e-08 | 22 / 3.76249515e-07 | True | True | strict_smaller_and_recovered |
| A | 202612703 | 23 / 1.06963551e-07 | 21 / 8.6810227e-07 | True | True | strict_smaller_and_recovered |
| A | 202612704 | 27 / 8.62912858e-08 | 19 / 2.86917069e-07 | True | True | strict_smaller_and_recovered |
| B | 202612711 | 18 / 4.26550024e-08 | 18 / 4.26550024e-08 | False | True | strict_recovered_not_smaller |
| B | 202612712 | 18 / 7.30811284e-07 | 18 / 7.30811284e-07 | False | True | strict_recovered_not_smaller |
| B | 202612713 | 24 / 1.90470761e-08 | 18 / 8.26390045e-08 | True | True | strict_smaller_and_recovered |
| B | 202612714 | 18 / 9.69437745e-07 | missing / — | None | None | incomplete_missing_model |

## Candidate equations and per-run work

### A-202612701
Search status `completed`, native stop `cancelled`, capture `completed_100s_result`; final committed generation 2070, best discovery generation 1820, elapsed 100.030366s.
Work: 99408 candidate evaluations; 28 returned selectors; fitting loss attempts 1317517; LM objective/Jacobian evaluations 1312223/584377; LM mathematical operations 1090381867; process CPU 81.318s; process-tree CPU 81.920s; charged CPU/wall 89.987/103.901s.
- **Lowest training loss:** 27 nodes; train NRMSE 5.60300154e-08; held-out NRMSE 5.12812414e-08; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `((0.39166668988313424 - (sin((x0 * (-0.43201716900769088))) * (0.6480145592120774 - ((0.25226240613969092 * x0) - (sin(x0) * (-0.00088148703680217657)))))) + sin(((0.0040441712725153298 * x0) - (sin(x0) * 0.097816616054011832))))`
- **Simplest, train NRMSE ≤ 0.01:** 7 nodes; train NRMSE 0.00760332908; held-out NRMSE 0.00711985987; recovery False; source-divisor validity `valid_proven`; exact form not exact; approximate form not decidable; literal `sin` present False.
  Equation: `(((-0.7668244443938822) / (2.1547859005958938 + x0)) - (-0.74119607874465898))`
- **Simplest, train NRMSE ≤ 1e-6:** 18 nodes; train NRMSE 8.18160371e-07; held-out NRMSE 7.3428688e-07; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `((0.39166653937225743 - (sin(((-0.4356493239828117) * x0)) * ((x0 * (-0.25102777285561378)) - (-0.65648438211090698)))) + sin((sin(x0) * (-0.099821132503872381))))`
### B-202612711
Search status `completed`, native stop `cancelled`, capture `completed_100s_result`; final committed generation 2785, best discovery generation 2016, elapsed 100.004370s.
Work: 133728 candidate evaluations; 18 returned selectors; fitting loss attempts 1640365; LM objective/Jacobian evaluations 1631233/722104; LM mathematical operations 1092570790; process CPU 81.624s; process-tree CPU 82.170s; charged CPU/wall 90.294/103.845s.
- **Lowest training loss:** 18 nodes; train NRMSE 4.77793931e-08; held-out NRMSE 4.26550024e-08; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(((-0.16248064475003848) - powi(((0.11311152161619183 * x0) + (-0.69484692670763737)),2)) * ((-0.31247961254675732) - powi((sin((0.33231884623657831 * x0)) + 0.44675487086148225),2)))`
- **Simplest, train NRMSE ≤ 0.01:** 5 nodes; train NRMSE 0.00400528131; held-out NRMSE 0.0037423301; recovery False; source-divisor validity `valid_proven`; exact form not exact; approximate form not decidable; literal `sin` present False.
  Equation: `(1.1507393278349507 / (3.4750373091371087 - x0))`
- **Simplest, train NRMSE ≤ 1e-6:** 18 nodes; train NRMSE 4.77793931e-08; held-out NRMSE 4.26550024e-08; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(((-0.16248064475003848) - powi(((0.11311152161619183 * x0) + (-0.69484692670763737)),2)) * ((-0.31247961254675732) - powi((sin((0.33231884623657831 * x0)) + 0.44675487086148225),2)))`
### A-202612702
Search status `completed`, native stop `cancelled`, capture `completed_100s_result`; final committed generation 2137, best discovery generation 1994, elapsed 100.052524s.
Work: 102624 candidate evaluations; 20 returned selectors; fitting loss attempts 1234806; LM objective/Jacobian evaluations 1229533/556117; LM mathematical operations 1144673873; process CPU 82.873s; process-tree CPU 83.320s; charged CPU/wall 91.539/103.887s.
- **Lowest training loss:** 28 nodes; train NRMSE 7.49590377e-08; held-out NRMSE 6.90155456e-08; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(((0.15901171360919308 * x0) - sin((((-0.7454688336096803) * x0) - (((x0 * (-0.0011823504657001264)) - 0.0040974124879207445) * sin(x0))))) - sin((((((-0.01066307493119562) * x0) - (-0.77621611743152064)) * x0) - 0.40244231819187237)))`
- **Simplest, train NRMSE ≤ 0.01:** 8 nodes; train NRMSE 0.00111852464; held-out NRMSE 0.00104345905; recovery False; source-divisor validity `valid_proven`; exact form not exact; approximate form max coefficient difference 0.17; agreement ≤0.01: False; literal `sin` present False.
  Equation: `(((-0.10632696910504195) * powi(((-0.89638260183119189) + x0),2)) - (-0.4767889244828743))`
- **Simplest, train NRMSE ≤ 1e-6:** 22 nodes; train NRMSE 4.11742626e-07; held-out NRMSE 3.76249515e-07; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(0.22178650644905246 * ((((((-0.17820967654194575) * x0) - (-0.85235071238967941)) * x0) - (-0.76609218414894764)) - sin(((((x0 * (-0.042134701992423286)) - (-0.79444363732797862)) * x0) - 1.5545755163681942))))`
### B-202612712
Search status `completed`, native stop `cancelled`, capture `completed_100s_result`; final committed generation 2472, best discovery generation 1046, elapsed 100.013715s.
Work: 118704 candidate evaluations; 14 returned selectors; fitting loss attempts 1579939; LM objective/Jacobian evaluations 1572047/711516; LM mathematical operations 1133745518; process CPU 81.035s; process-tree CPU 81.590s; charged CPU/wall 89.721/103.956s.
- **Lowest training loss:** 18 nodes; train NRMSE 8.04393211e-07; held-out NRMSE 7.30811284e-07; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `((2.7683123816251256 - sin(((0.70582943131181453 / ((x0 - (-6.2022057347538899)) / (5.3986372227266353 - x0))) - (x0 * 0.68912183213755829)))) / 6.6332418917981277)`
- **Simplest, train NRMSE ≤ 0.01:** 5 nodes; train NRMSE 0.00400528131; held-out NRMSE 0.00374233009; recovery False; source-divisor validity `valid_proven`; exact form not exact; approximate form not decidable; literal `sin` present False.
  Equation: `(1.1507393273100619 / (3.4750373076874541 - x0))`
- **Simplest, train NRMSE ≤ 1e-6:** 18 nodes; train NRMSE 8.04393211e-07; held-out NRMSE 7.30811284e-07; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `((2.7683123816251256 - sin(((0.70582943131181453 / ((x0 - (-6.2022057347538899)) / (5.3986372227266353 - x0))) - (x0 * 0.68912183213755829)))) / 6.6332418917981277)`
### A-202612703
Search status `completed`, native stop `cancelled`, capture `completed_100s_result`; final committed generation 1842, best discovery generation 1765, elapsed 100.026400s.
Work: 88464 candidate evaluations; 21 returned selectors; fitting loss attempts 1246198; LM objective/Jacobian evaluations 1241788/560526; LM mathematical operations 1109577649; process CPU 82.467s; process-tree CPU 82.970s; charged CPU/wall 91.133/103.882s.
- **Lowest training loss:** 23 nodes; train NRMSE 1.17975957e-07; held-out NRMSE 1.06963551e-07; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(sin((sin(((0.32280693861240123 * x0) - (-7.6330005613346312))) + (-1.5304357880339832))) + sin((sin(((0.3831923979901371 * x0) - (-7.0847127965131538))) + (0.44559754675649116 + (0.052002162362454328 * x0)))))`
- **Simplest, train NRMSE ≤ 0.01:** 8 nodes; train NRMSE 0.00228626022; held-out NRMSE 0.00212644637; recovery False; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(sin(((0.48557495552815816 * x0) - (-7.4400868923541035))) + (-0.52410202990746246))`
- **Simplest, train NRMSE ≤ 1e-6:** 21 nodes; train NRMSE 9.520598e-07; held-out NRMSE 8.6810227e-07; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(sin((sin(((-0.46160242138402596) * x0)) + (-2.5528902100071238))) + sin((sin(((0.40076624362528568 * x0) - (-6.7102139689653724))) + (1.483821562410591 + (0.25041133423533746 * x0)))))`
### B-202612713
Search status `completed`, native stop `cancelled`, capture `completed_100s_result`; final committed generation 2583, best discovery generation 1128, elapsed 100.027393s.
Work: 124032 candidate evaluations; 18 returned selectors; fitting loss attempts 1451458; LM objective/Jacobian evaluations 1442944/632159; LM mathematical operations 1087255570; process CPU 82.256s; process-tree CPU 82.780s; charged CPU/wall 90.933/103.928s.
- **Lowest training loss:** 24 nodes; train NRMSE 2.05150718e-08; held-out NRMSE 1.90470761e-08; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `((1.6251137983260666 + sin((x0 + ((-0.84079669797489531) - (x0 * 0.38162066129471689))))) * (0.37552002918024707 - (x0 * (0.049709970567637547 - (x0 * ((-0.0021152575341257147) - (x0 * (-0.00083702561605845385))))))))`
- **Simplest, train NRMSE ≤ 0.01:** 5 nodes; train NRMSE 0.00400528131; held-out NRMSE 0.0037423301; recovery False; source-divisor validity `valid_proven`; exact form not exact; approximate form not decidable; literal `sin` present False.
  Equation: `((-1.1507393274526823) / (x0 - 3.4750373079859798))`
- **Simplest, train NRMSE ≤ 1e-6:** 18 nodes; train NRMSE 8.9635198e-08; held-out NRMSE 8.26390045e-08; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(0.53304898746395613 - (sin(((x0 * 0.68633813035449187) + (-1.1910250363606472))) * ((-0.21815820394110066) - (x0 * ((-0.059874338250104839) - (x0 * (-0.0014474249988206279)))))))`
### A-202612704
Search status `completed`, native stop `cancelled`, capture `completed_100s_result`; final committed generation 1729, best discovery generation 1599, elapsed 100.056038s.
Work: 83040 candidate evaluations; 21 returned selectors; fitting loss attempts 1285301; LM objective/Jacobian evaluations 1281536/580561; LM mathematical operations 1211763228; process CPU 83.151s; process-tree CPU 83.640s; charged CPU/wall 91.832/103.925s.
- **Lowest training loss:** 27 nodes; train NRMSE 9.34233302e-08; held-out NRMSE 8.62912858e-08; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `(((-0.36093673888630795) - (x0 * (0.059164497756820915 - (x0 * ((-0.021453553971760759) - (x0 * (-0.00082084060936328063))))))) - sin(((x0 - (x0 * 1.1859166286447802)) - sin((1.0198068545458512 - (x0 * (-0.35658086333293582)))))))`
- **Simplest, train NRMSE ≤ 0.01:** 8 nodes; train NRMSE 0.00228626022; held-out NRMSE 0.00212644637; recovery False; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `((-0.52410202990665089) - sin(((-7.4400868923517827) - (x0 * 0.48557495552753605))))`
- **Simplest, train NRMSE ≤ 1e-6:** 19 nodes; train NRMSE 3.16300448e-07; held-out NRMSE 2.86917069e-07; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `((-0.52112540969995158) - sin((((-0.17340945309503752) - (x0 * (0.38117782258254662 - (x0 * (-0.02347993136758646))))) - sin(((-4.4959047053050814) - (x0 * 0.34765129469629547))))))`
### B-202612714
Search status `completed`, native stop `cancelled`, capture `completed_100s_result`; final committed generation 3038, best discovery generation 2698, elapsed 100.033155s.
Work: 145872 candidate evaluations; 20 returned selectors; fitting loss attempts 1759999; LM objective/Jacobian evaluations 1748814/759198; LM mathematical operations 1060593840; process CPU 82.052s; process-tree CPU 82.700s; charged CPU/wall 90.737/103.953s.
- **Lowest training loss:** 18 nodes; train NRMSE 1.09966777e-06; held-out NRMSE 9.69437745e-07; recovery True; source-divisor validity `valid_proven`; exact form uncertain; approximate form not decidable; literal `sin` present True.
  Equation: `((sin(((x0 + 0.091737573092116179) + ((x0 + (x0 - (-7.2354194244652152))) / (x0 + (-7.010955875415525))))) - (-1.8027771842874936)) * 0.33207791325177172)`
- **Simplest, train NRMSE ≤ 0.01:** 5 nodes; train NRMSE 0.00400528131; held-out NRMSE 0.0037423301; recovery False; source-divisor validity `valid_proven`; exact form not exact; approximate form not decidable; literal `sin` present False.
  Equation: `((-1.1507393274934108) / ((-3.47503730819408) + x0))`
- **Simplest, train NRMSE ≤ 1e-6:** no qualifying candidate. no source-domain-valid candidate met normalized training RMSE <= 1e-06

## Structural and domain assessment

No prospective selected equation was established as an exact identity to its target. The assessor marked **6/23** available selections not identical and **17/23 uncertain**; it did not label any exact identity. Approximate coefficient comparison is separate: only one model admitted the frozen rational-rescaling comparison, with maximum coefficient difference 0.17 (not within 0.01); the other 22 were not decidable under the frozen component comparison, chiefly because their sine basis differed or the forms were not safely reducible. Literal `sin` presence records operator use only and does not establish recovery of the mixed generating form. Every available selected equation was proven source-divisor-valid on closed [-1,1] by the interval/root assessor. The frozen target denominator minima are 1.08 for A and 1.06 for B.

The structural assessor compares exact symbolic identity only when it can reduce the candidate against the frozen target without losing source-domain restrictions. Differing or nested sine structures remain uncertain. Approximate rational agreement normalizes common numerator/denominator scale and compares coefficients only when the component structure is decidable; it is not inferred from held-out fit.

## Capture and execution coverage

All eight target launches completed with process status `completed`, native stop `cancelled` at the first committed generation at or after 100 seconds, a final JSON output, and a durable atomic snapshot. Search elapsed times were approximately 100.0 seconds; process CPU and supervisor charges are listed per run above. Each returned output included a best-so-far equation and the public final Pareto frontier. Target capture coverage is 8/8; there were no target timeouts, missing outputs, or replacements.

The optional generation snapshot callback was unset by default and used only by the study adapter. It received already-scored committed states, wrote the best-so-far and candidate set with run ID/generation/elapsed time atomically, and requested stop only at a committed boundary. A deterministic same-seed regression showed the capture-on/off search returned the same equation, score, candidate count, training work, and RNG state.

The qualification used unrelated synthetic sinusoid data through the real bounded runner. A completed full-window run returned at 100.015 seconds. A separate forced timeout had empty stdout but preserved an atomic generation-378 snapshot at 5.314 seconds; freeze, scoring, and aggregation consumed that snapshot successfully. An earlier pre-qualification attempt overran to the outer cutoff and is retained as a failed rehearsal, not counted as a target launch.

Qualification charges: the final v3 five-invocation package used 107.809 charged CPU seconds and 124.657 charged wall seconds; the completed full-window process itself used 88.689 CPU seconds and 103.877 wall seconds. The forced-timeout process used 8.000 charged CPU and 9.033 wall seconds despite only 5.314 seconds of in-process elapsed time. The earlier failed v2 full-window attempt charged 115.000 CPU and 118.033 wall seconds.

## Offline post-run correction and verification limits

The eight target searches charged 726.176 CPU seconds and 831.275 wall seconds. The first bounded target freeze stage exited nonzero with `NameError: select is not defined`; its receipt and empty output are retained and charged another 3.830 CPU / 4.105 wall seconds. The frozen target ledger therefore reports 730.005 CPU / 835.380 wall seconds over nine reserved invocations, below the frozen 1,012 CPU / 1,076 wall ceilings. After that failure, selector freezing, scoring, aggregation, and additive verification were completed offline from the saved search output and snapshots, outside the bounded ledger; no separate bounded receipts or resource charges exist for those offline stages, so their resource use is unknown. They performed no new target search or fit.

The target bounded package’s live `verify-program` now refuses because the original assessor runtime path no longer matches the assessor SHA recorded at freeze (`9600c4b1e76bd7ed4eb674a8a14c8687861c8758111f3ea3f50407f9355a27b4`). The v1 assessor bytes are not retained; the corrected offline assessor source has a distinct SHA (see the evidence manifest) and distinct output. Original target stdout, receipts, reservations, snapshots, frozen selector output, and process ledgers are retained. The additive verifier checks their hashes and recomputes scores but does not claim that the historical live runtime check passed. The freeze-stage `NameError` and this assessor-source limitation are included in the evidence rather than hidden.

## Separate retrospective result from PR #103

Applying the 1e-6 selector offline to the two captured #103 trajectories found a smaller strict model with held-out recovery on both: A/202612602 changed from 31 to 24 nodes (normalized RMSE 2.45205e-8 to 9.72125e-8), and B/202612611 changed from 24 to 16 nodes (5.31582e-8 to 5.94200e-7). The other six #103 runs had no saved equation and remain missing. This is a retrospective re-selection of saved candidates, not part of the prospective eight-run denominator and not a new fit/search.

## Recommendation

The strict training-accuracy constraint often removed unnecessary structure on A while keeping held-out recovery, but it simplified only one B trajectory and one strict qualifier was missing. The evidence supports keeping accuracy-constrained selection as an offline or opt-in model-selection policy for confirmation, not replacing the ordinary lowest-loss default: the Pareto candidate set can lack a strict qualifier, and structural recovery remained unresolved for most selected forms.

## Reproduction and evidence

See [study plan](../plan/study-plan.json), [frozen program](frozen-v1/program.json), [synthetic qualification](../qualification/protocol.json), [scorecard CSV](scorecard.csv), [frozen selector records](frozen-selectors.json), and [read-only verifier](../source/verify_evidence.py). The manifest contains checksums for all included inputs, outputs, receipts, snapshots, source, and ledgers.
