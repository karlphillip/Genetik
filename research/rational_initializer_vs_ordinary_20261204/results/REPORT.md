# Rational initializer vs ordinary symbolic search

Base: `267ffb1f4ea5859f6779df3d8ebdb46cdc679475` (freshly fetched `origin/main`, merged #100 tip). No production source changed.

## Result

With identical search settings and a 120-second outer allowance per launch, rational-seeded search beat ordinary search in **6/8 pairs**, tied 0, lost 2, with 0 incomplete pairs. By task: A 4/4 seeded wins; B 2/4 seeded wins and 2/4 losses.

The 1e-6 held-out recovery threshold was crossed by **neither arm on either task** (0/8 each). The initializer’s effect and whether search improved it are separate: all 8 seeded expressions were admitted; the final seeded winner improved on its offered seed on held-out data in **3/8 runs**, tied in 5/8, and was worse in none. On mixed task B, it improved in 3/4 runs and tied in 1/4. All four A winners were exactly the offered initializer, with unchanged held-out error.

The task A fitter stopped at `ResourceLimit` (`design operation allowance`) after scoring a valid rational model. It offered the same rational expression in all four seeds, with a nonconstant denominator and a source divisor proved valid on [-1,1]. Search selected that exact expression in all four A seeded runs. For task B, the fitter likewise stopped at `ResourceLimit` after scoring a model, but the selected expression was a quadratic polynomial divided by 1. It therefore missed both the target’s nonconstant denominator and sine term. Search improved that offered seed on B three times and tied once, but the paired comparison still lost twice when ordinary search found a better fit. The initializer provides a useful starting basin for A and sometimes helps on B; it did not provide numerical recovery.

## Frozen protocol and qualification

Training and held-out rows were fixed at 31 and 32 per task. Search/fitting received training CSVs only; held-out inputs were opened by scoring stages after the frozen-winner stage. Four fresh paired seeds per task were run in balanced order. Both arms used the public `symbolicRegression` API, the same grammar, population/search budgets, ordinary LM settings, one reserved initializer slot, and one core. The ordinary arm supplied an empty initial-expression batch; the seeded arm invoked `rationalInitialExpressionProvider` with one shared degree-(2,2), 3,800-work-unit configuration. The seeded fitter used ordinary initialization scoring (`refineWithLM=false`).

Each search launch had a 120-second total envelope: 117 seconds for the bounded worker plus the bounded runner’s three-second supervisor allowance. This envelope included seeded fitting. Each arm received 120 candidate evaluations and 3,000 training-loss attempts. The scorer normalized held-out RMSE by `max(1, training-target RMS)`; recovery is <=1e-6; paired ties are absolute error differences <=1e-12.

The actual binary and scorer were exercised through bounded synthetic packages before target freeze. The final four-stage synthetic rehearsal completed ordinary search, seeded search, winner freezing, and independent scoring. Both models’ independently recomputed training predictions matched their native vectors. Earlier synthetic-only preparation packages are preserved, including failed adapter rehearsals; these did not execute target data. Synthetic qualification receipts total 35.612833 charged CPU seconds and 36.642143 charged wall seconds across 11 bounded invocations. The target package charged 72.399925 CPU seconds and 75.242096 wall seconds across 22 bounded invocations (16 searches plus verification, winner freeze, two scoring stages, aggregation, and recovery). The frozen package cap was 2,118 charged CPU and wall seconds.

All 16 target processes completed and returned a winner. Each run used 120 candidate evaluations. The candidate initializer consumed 3,689 fitter work units in every seeded run; ordinary runs consumed zero initializer work. Search-side training loss attempts ranged from 558 to 1,644; the detailed loss, row, fitting, LM evaluation/Jacobian/operation counters are in the per-run CSV. Final native prediction vectors matched independent evaluation on all 31 training rows. Measured search-process-tree CPU ranged 0.330–0.836 seconds for ordinary and 0.413–0.698 seconds for seeded runs. End-to-end elapsed wall time ranged 0.387–1.041 seconds and 0.477–0.847 seconds, respectively, including startup and supervision. Final whole-domain checks: 15/16 proved valid, 1/16 uncertain (task B seed 202612413 ordinary), zero sampled-invalid. All eight offered initializers were proved valid on [-1,1]. The uncertain result is retained as uncertain, not counted as invalid.

## Paired held-out scorecard

Normalized RMSE values; seeded delta is seeded minus ordinary. “Seed→winner” reports the seeded winner relative to its offered expression on held-out score. Full equations and work counters appear in [the complete CSV](scorecard.csv), [the pair CSV](paired-outcomes.csv), and [the JSON assessment](assessment.json).

| Task | Seed | Ordinary final | Seed offered | Seeded final | Seeded Δ ordinary | Seed → winner | Pair |
|---|---:|---:|---:|---:|---:|---|---|
| A | 202612401 | 0.0248477344 | 0.000562563583 | 0.000562563583 | -0.0242851708 | tie | seeded_better |
| A | 202612402 | 0.149327877 | 0.000562563583 | 0.000562563583 | -0.148765313 | tie | seeded_better |
| A | 202612403 | 0.0341710493 | 0.000562563583 | 0.000562563583 | -0.0336084857 | tie | seeded_better |
| A | 202612404 | 0.149327877 | 0.000562563583 | 0.000562563583 | -0.148765313 | tie | seeded_better |
| B | 202612411 | 0.00184110873 | 0.046985948 | 0.0210941094 | 0.0192530007 | improved | seeded_worse |
| B | 202612412 | 0.0478743424 | 0.046985948 | 0.0246098391 | -0.0232645033 | improved | seeded_better |
| B | 202612413 | 0.0103321592 | 0.046985948 | 0.0421344014 | 0.0318022422 | improved | seeded_worse |
| B | 202612414 | 0.187053076 | 0.046985948 | 0.046985948 | -0.140067128 | tie | seeded_better |

## Per-pair equations and divisor assessment

### Task A, seed 202612401

- Ordinary: `powi((sin((((-0.95383602942432688) * x0) + (x0 - 0.17917128580629335))) * (-3.9889349305643615)),2)`; normalized RMSE 0.0248477344; domain `valid_proven`.
- Offered initializer: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; seed-to-winner `tie`.

### Task A, seed 202612402

- Ordinary: `0.51820367003780332`; normalized RMSE 0.149327877; domain `valid_proven`.
- Offered initializer: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; seed-to-winner `tie`.

### Task A, seed 202612403

- Ordinary: `(0.51820367003825529 - (x0 * 0.25201469789134984))`; normalized RMSE 0.0341710493; domain `valid_proven`.
- Offered initializer: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; seed-to-winner `tie`.

### Task A, seed 202612404

- Ordinary: `0.51820367014645619`; normalized RMSE 0.149327877; domain `valid_proven`.
- Offered initializer: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `(((0.47762662170747217 + ((-0.2366998597018615) * x0)) + (0.107112832131702 * powi(x0,2))) / (1.0 + (0.027816299435242883 * x0)))`; normalized RMSE 0.000562563583; domain `valid_proven`; seed-to-winner `tie`.

### Task B, seed 202612411

- Ordinary: `((x0 - (-0.35577965952571633)) * ((((x0 - 0.25577570036544739) * x0) * (-0.30602088491394952)) - (-0.84230917329361998)))`; normalized RMSE 0.00184110873; domain `valid_proven`.
- Offered initializer: `(((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2))) / 1.0)`; normalized RMSE 0.046985948; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `((x0 - (-0.38682942539296)) * (powi((-0.90757675983982344),2) + ((-0.23021096795425927) * powi(x0,2))))`; normalized RMSE 0.0210941094; domain `valid_proven`; seed-to-winner `improved`.

### Task B, seed 202612412

- Ordinary: `((x0 / 1.4824133984404) + 0.28879529752886218)`; normalized RMSE 0.0478743424; domain `valid_proven`.
- Offered initializer: `(((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2))) / 1.0)`; normalized RMSE 0.046985948; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `((sin(((-3.365317989153207) - x0)) + (sin(6.3628866899277199) * powi((x0 + (-1.0589772713112453)),2))) / 1.0439760894299162)`; normalized RMSE 0.0246098391; domain `valid_proven`; seed-to-winner `improved`.

### Task B, seed 202612413

- Ordinary: `(((x0 - (x0 - 0.28879529752904604)) - (sin((sin(x0) * powi((x0 / 1.2580180212644672),2))) / (sin((-6.1162871837401394)) + powi(sin((x0 / (-0.6073022485909606))),2)))) + x0)`; normalized RMSE 0.0103321592; domain `uncertain`.
- Offered initializer: `(((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2))) / 1.0)`; normalized RMSE 0.046985948; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `sin((x0 + sin((0.33342998168996923 + ((-0.25575798376044978) * x0)))))`; normalized RMSE 0.0421344014; domain `valid_proven`; seed-to-winner `improved`.

### Task B, seed 202612414

- Ordinary: `(0.28879529752904409 + x0)`; normalized RMSE 0.187053076; domain `valid_proven`.
- Offered initializer: `(((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2))) / 1.0)`; normalized RMSE 0.046985948; domain `valid_proven`; admitted `yes`.
- Seeded final winner: `((0.29967647088979527 + (0.6745756622626754 * x0)) + ((-0.030603300077107161) * powi(x0,2)))`; normalized RMSE 0.046985948; domain `valid_proven`; seed-to-winner `tie`.

## Per-run resource record

Search-work counters and time measurements are preserved per run in `scorecard.csv` and each bounded receipt. `initializer_work_units` is separate from search loss/row/fitting work; `search_cpu_seconds` excludes the rational initializer CPU, while `binary_total_cpu_seconds` includes it. `process_tree_cpu_seconds` and `elapsed_wall_seconds` come from the bounded run receipt. Process status and equation availability are separate fields.

## Reproduction and verification

The target freeze is [study-plan.json](../plan/study-plan.json), [freeze-record.json](../plan/freeze-record.json), and [the bounded program](../frozen/program.json). Frozen winners were emitted before either held-out scoring stage. `python3 research/rational_initializer_vs_ordinary_20261204/source/verify_evidence.py` checks the additive evidence manifest, frozen outputs, score recomputation, model identities, and paired decisions without fitting or searching. The bounded ledger can be independently checked with `python3 scripts/research_execution.py verify-program --protocol-dir research/rational_initializer_vs_ordinary_20261204/frozen`.
