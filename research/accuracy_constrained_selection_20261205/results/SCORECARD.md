# Scorecard

Strict accuracy-constrained selection simplified while retaining recovery in **5/8** planned pairs (A 4/4; B 1/4). Lowest-loss recovery: 8/8. Strict model available/recovered: 7/8.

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

## Equation rows

### A-202612701

**Lowest training loss:** 27 nodes; held-out NRMSE 5.12812414e-08; recovered True; domain valid_proven
`((0.39166668988313424 - (sin((x0 * (-0.43201716900769088))) * (0.6480145592120774 - ((0.25226240613969092 * x0) - (sin(x0) * (-0.00088148703680217657)))))) + sin(((0.0040441712725153298 * x0) - (sin(x0) * 0.097816616054011832))))`
**Simplest, train NRMSE ≤ 0.01:** 7 nodes; held-out NRMSE 0.00711985987; recovered False; domain valid_proven
`(((-0.7668244443938822) / (2.1547859005958938 + x0)) - (-0.74119607874465898))`
**Simplest, train NRMSE ≤ 1e-6:** 18 nodes; held-out NRMSE 7.3428688e-07; recovered True; domain valid_proven
`((0.39166653937225743 - (sin(((-0.4356493239828117) * x0)) * ((x0 * (-0.25102777285561378)) - (-0.65648438211090698)))) + sin((sin(x0) * (-0.099821132503872381))))`

### B-202612711

**Lowest training loss:** 18 nodes; held-out NRMSE 4.26550024e-08; recovered True; domain valid_proven
`(((-0.16248064475003848) - powi(((0.11311152161619183 * x0) + (-0.69484692670763737)),2)) * ((-0.31247961254675732) - powi((sin((0.33231884623657831 * x0)) + 0.44675487086148225),2)))`
**Simplest, train NRMSE ≤ 0.01:** 5 nodes; held-out NRMSE 0.0037423301; recovered False; domain valid_proven
`(1.1507393278349507 / (3.4750373091371087 - x0))`
**Simplest, train NRMSE ≤ 1e-6:** 18 nodes; held-out NRMSE 4.26550024e-08; recovered True; domain valid_proven
`(((-0.16248064475003848) - powi(((0.11311152161619183 * x0) + (-0.69484692670763737)),2)) * ((-0.31247961254675732) - powi((sin((0.33231884623657831 * x0)) + 0.44675487086148225),2)))`

### A-202612702

**Lowest training loss:** 28 nodes; held-out NRMSE 6.90155456e-08; recovered True; domain valid_proven
`(((0.15901171360919308 * x0) - sin((((-0.7454688336096803) * x0) - (((x0 * (-0.0011823504657001264)) - 0.0040974124879207445) * sin(x0))))) - sin((((((-0.01066307493119562) * x0) - (-0.77621611743152064)) * x0) - 0.40244231819187237)))`
**Simplest, train NRMSE ≤ 0.01:** 8 nodes; held-out NRMSE 0.00104345905; recovered False; domain valid_proven
`(((-0.10632696910504195) * powi(((-0.89638260183119189) + x0),2)) - (-0.4767889244828743))`
**Simplest, train NRMSE ≤ 1e-6:** 22 nodes; held-out NRMSE 3.76249515e-07; recovered True; domain valid_proven
`(0.22178650644905246 * ((((((-0.17820967654194575) * x0) - (-0.85235071238967941)) * x0) - (-0.76609218414894764)) - sin(((((x0 * (-0.042134701992423286)) - (-0.79444363732797862)) * x0) - 1.5545755163681942))))`

### B-202612712

**Lowest training loss:** 18 nodes; held-out NRMSE 7.30811284e-07; recovered True; domain valid_proven
`((2.7683123816251256 - sin(((0.70582943131181453 / ((x0 - (-6.2022057347538899)) / (5.3986372227266353 - x0))) - (x0 * 0.68912183213755829)))) / 6.6332418917981277)`
**Simplest, train NRMSE ≤ 0.01:** 5 nodes; held-out NRMSE 0.00374233009; recovered False; domain valid_proven
`(1.1507393273100619 / (3.4750373076874541 - x0))`
**Simplest, train NRMSE ≤ 1e-6:** 18 nodes; held-out NRMSE 7.30811284e-07; recovered True; domain valid_proven
`((2.7683123816251256 - sin(((0.70582943131181453 / ((x0 - (-6.2022057347538899)) / (5.3986372227266353 - x0))) - (x0 * 0.68912183213755829)))) / 6.6332418917981277)`

### A-202612703

**Lowest training loss:** 23 nodes; held-out NRMSE 1.06963551e-07; recovered True; domain valid_proven
`(sin((sin(((0.32280693861240123 * x0) - (-7.6330005613346312))) + (-1.5304357880339832))) + sin((sin(((0.3831923979901371 * x0) - (-7.0847127965131538))) + (0.44559754675649116 + (0.052002162362454328 * x0)))))`
**Simplest, train NRMSE ≤ 0.01:** 8 nodes; held-out NRMSE 0.00212644637; recovered False; domain valid_proven
`(sin(((0.48557495552815816 * x0) - (-7.4400868923541035))) + (-0.52410202990746246))`
**Simplest, train NRMSE ≤ 1e-6:** 21 nodes; held-out NRMSE 8.6810227e-07; recovered True; domain valid_proven
`(sin((sin(((-0.46160242138402596) * x0)) + (-2.5528902100071238))) + sin((sin(((0.40076624362528568 * x0) - (-6.7102139689653724))) + (1.483821562410591 + (0.25041133423533746 * x0)))))`

### B-202612713

**Lowest training loss:** 24 nodes; held-out NRMSE 1.90470761e-08; recovered True; domain valid_proven
`((1.6251137983260666 + sin((x0 + ((-0.84079669797489531) - (x0 * 0.38162066129471689))))) * (0.37552002918024707 - (x0 * (0.049709970567637547 - (x0 * ((-0.0021152575341257147) - (x0 * (-0.00083702561605845385))))))))`
**Simplest, train NRMSE ≤ 0.01:** 5 nodes; held-out NRMSE 0.0037423301; recovered False; domain valid_proven
`((-1.1507393274526823) / (x0 - 3.4750373079859798))`
**Simplest, train NRMSE ≤ 1e-6:** 18 nodes; held-out NRMSE 8.26390045e-08; recovered True; domain valid_proven
`(0.53304898746395613 - (sin(((x0 * 0.68633813035449187) + (-1.1910250363606472))) * ((-0.21815820394110066) - (x0 * ((-0.059874338250104839) - (x0 * (-0.0014474249988206279)))))))`

### A-202612704

**Lowest training loss:** 27 nodes; held-out NRMSE 8.62912858e-08; recovered True; domain valid_proven
`(((-0.36093673888630795) - (x0 * (0.059164497756820915 - (x0 * ((-0.021453553971760759) - (x0 * (-0.00082084060936328063))))))) - sin(((x0 - (x0 * 1.1859166286447802)) - sin((1.0198068545458512 - (x0 * (-0.35658086333293582)))))))`
**Simplest, train NRMSE ≤ 0.01:** 8 nodes; held-out NRMSE 0.00212644637; recovered False; domain valid_proven
`((-0.52410202990665089) - sin(((-7.4400868923517827) - (x0 * 0.48557495552753605))))`
**Simplest, train NRMSE ≤ 1e-6:** 19 nodes; held-out NRMSE 2.86917069e-07; recovered True; domain valid_proven
`((-0.52112540969995158) - sin((((-0.17340945309503752) - (x0 * (0.38117782258254662 - (x0 * (-0.02347993136758646))))) - sin(((-4.4959047053050814) - (x0 * 0.34765129469629547))))))`

### B-202612714

**Lowest training loss:** 18 nodes; held-out NRMSE 9.69437745e-07; recovered True; domain valid_proven
`((sin(((x0 + 0.091737573092116179) + ((x0 + (x0 - (-7.2354194244652152))) / (x0 + (-7.010955875415525))))) - (-1.8027771842874936)) * 0.33207791325177172)`
**Simplest, train NRMSE ≤ 0.01:** 5 nodes; held-out NRMSE 0.0037423301; recovered False; domain valid_proven
`((-1.1507393274934108) / ((-3.47503730819408) + x0))`
**Simplest, train NRMSE ≤ 1e-6:** missing qualifier
