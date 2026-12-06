# PR #107 retrospective evaluation on PR #104 archived pools

## Scope and provenance

This is a **retrospective** evaluation: PR #104's historical held-out outcomes were already known before these eight post-search calls. The task worktree started from freshly fetched `origin/main` at `1ae82a48ce5a20b02edeb68fabd5a9c4a540caa0` (the PR #107 merge). The archive's 136-file v1 checksum manifest and five-file v4 addendum match. The v3 addendum's evidence files match except its recorded `genetik/SymbolicRegression.hpp` checksum, which differs because #107 changed that header after the earlier archive; no archived data or ledger file changed.

The eight saved snapshots were verified against those manifests. The v3 manifest's `genetik/SymbolicRegression.hpp` hash is the historical file at the pinned #104 merge (`b3c828ff63e77f578d274ed57b72b3dcf236119b`, SHA-256 `59dfcf65d1d8d904a82ef8ba820e9dd5fc994e860435e37c4e95a17609768e34`). PR #105 changed that header; its merge (`c1332905371cf28a375cd45fb65a851fba34e580`) has SHA-256 `a7a033550a201f513cd0b2e16c1d483bc1fd83b638ce8e41161488f6213cd16e`, which PR #107 preserved at `1ae82a48ce5a20b02edeb68fabd5a9c4a540caa0`. The read-only verifier checks the historical bytes at all three pinned revisions.

In #104, the `ExpressionGrammar` discrete constant set was its default `{-2, -1, 0, 1, 2}`; the replay explicitly set `{-8, 8}`. Both used the same continuous literal interval `[-8, 8]`. Thus the replay added the discrete `+8` endpoint while retaining the shared continuous range. An audit of all 160 equations in the saved ordered pools found no `+8` literal, so this discrete-set difference excluded no original term. No refitting or search was performed for this correction.

In each pool, `best_so_far` exactly matches the first committed candidate. That incumbent was supplied as `SymbolicRegressionResult.best`; the remaining archived candidates were supplied as the retained frontier, preserving their order. The original task training CSVs and expression limits were used.

Before target fitting, [PRETARGET_FREEZE.json](PRETARGET_FREEZE.json) fixed the snapshot and input hashes, one shared grammar/configuration, limits, API tie order, scoring procedure, and retrospective label. The frozen API settings were pool size 32, at most 256 pairs, 31 rows, 32 MiB workspace, 1,000,000 work units, and source-divisor certification over closed `[-1,1]`. The original grammar was `+ - * / sin powi(x,2)` with expression limits 31 nodes, depth 8, absolute constants 8, and 1,024 arithmetic operations. Fitting and selection used training rows only.

The public API recomputed training MSE for every one of the 160 archived candidates. All 160 values matched the recorded scores exactly; this includes all eight incumbents. The exact frozen target path then passed a synthetic qualification, selecting `1 + 2*x0` with MSE 0. Only after the eight target selections were serialized and SHA-256 frozen were held-out rows read by the independent scorer using the original normalized RMSE and `1e-6` recovery threshold. No evolutionary searches ran; there were exactly eight target API calls.

## Eight-pool scorecard

Paired error change is selected NRMSE minus incumbent NRMSE, so negative would be better. Work units and CPU seconds are measurements of the executed configuration: `work` is the API's charged work-unit total, and the runner measured API process CPU with `std::clock()` around each call. The plan's mention of wall time does not describe an available measurement; no API-call wall-time value was recorded. All equations stayed unchanged, so expression size is unchanged. `valid_proven` is the corrected source-divisor assessment on `[-1,1]`.

| Pool | API result | Incumbent → selected NRMSE | Δ NRMSE | Recovery | Nodes | Divisors | Added work | CPU (s) |
|---|---|---:|---:|---|---:|---|---:|---:|
| A-202612701 | pair_limit | 5.12812414e-08 → 5.12812414e-08 | +0 | retained | 27 → 27 | valid_proven (0) | 318,429 | 0.0842 |
| A-202612702 | complete | 6.90155456e-08 → 6.90155456e-08 | +0 | retained | 28 → 28 | valid_proven (0) | 234,274 | 0.0613 |
| A-202612703 | complete | 1.06963551e-07 → 1.06963551e-07 | +0 | retained | 23 → 23 | valid_proven (0) | 250,389 | 0.0655 |
| A-202612704 | complete | 8.62912858e-08 → 8.62912858e-08 | +0 | retained | 27 → 27 | valid_proven (0) | 255,512 | 0.0668 |
| B-202612711 | complete | 4.26550024e-08 → 4.26550024e-08 | +0 | retained | 18 → 18 | valid_proven (0) | 172,449 | 0.0460 |
| B-202612712 | complete | 7.30811284e-07 → 7.30811284e-07 | +0 | retained | 18 → 18 | valid_proven (3) | 112,391 | 0.0295 |
| B-202612713 | complete | 1.90470761e-08 → 1.90470761e-08 | +0 | retained | 24 → 24 | valid_proven (0) | 161,574 | 0.0439 |
| B-202612714 | complete | 9.69437745e-07 → 9.69437745e-07 | +0 | retained | 18 → 18 | valid_proven (1) | 207,500 | 0.0561 |


All eight selections were unchanged: 0 improved held-out errors, 0 worsened errors, and recovery was retained in 8/8. There were no work-limit resource stops or failures. A-202612701 reached the configured 256-pair cap (`pair_limit`) after 318,429 work units; the other seven completed. Total measured work was 1,712,518 units and total API process CPU time was 0.4534 seconds. Source-divisor validity was `valid_proven` in all eight; B-202612712 had three original source divisors, B-202612714 had one, and the other pools had none.

## Largest gain and loss

Every paired NRMSE change is exactly zero, so both extrema are tied at zero. The first pool is shown as a representative largest-gain tie and the last pool as a representative largest-loss tie. In both cases the #107 selected equation is the ordinary incumbent, with no retained term in the selected expression.

**Largest-gain tie — A-202612701** (27 retained terms supplied in archive order; pair cap reached):

```text
((0.39166668988313424 - (sin((x0 * (-0.43201716900769088))) * (0.6480145592120774 - ((0.25226240613969092 * x0) - (sin(x0) * (-0.00088148703680217657)))))) + sin(((0.0040441712725153298 * x0) - (sin(x0) * 0.097816616054011832))))
```

Selected equation: identical to the incumbent above. Retained terms used in the selected equation: none.

**Largest-loss tie — B-202612714** (19 retained terms supplied in archive order):

```text
((sin(((x0 + 0.091737573092116179) + ((x0 + (x0 - (-7.2354194244652152))) / (x0 + (-7.010955875415525))))) - (-1.8027771842874936)) * 0.33207791325177172)
```

Selected equation: identical to the incumbent above. Retained terms used in the selected equation: none.

## Recommendation

A fresh benchmark is not warranted on this result. #107 changed neither equation size nor held-out error in any pool, while adding about 0.45 CPU seconds total across the eight calls. This retrospective screen found no accuracy or size benefit to justify expanding compute. Production defaults remain unchanged.

## Evidence files

- `frozen-pools.tsv`: archive-ordered incumbent and retained pool passed to the runner.
- `baseline-reconciliation.tsv`: exact public-API MSE reconciliation for all 160 candidates.
- `synthetic-qualification.tsv`: synthetic run through the same public API configuration.
- `target-selections.tsv`: all eight #107 selections and complete returned work counters.
- `selection-freeze.json`: hash binding selections before held-out scoring.
- `heldout-scores.json` and `scorecard.csv`: independent held-out assessment.
- `retrospective_runner.cpp` and `score_frozen_targets.py`: study-only execution and scoring sources.

No archived package, input, snapshot, or ledger was modified. The #107 production defaults were not changed.
