# Accuracy-constrained equation selection

This package records the prospective follow-up to PR #103. It compares three training-only selectors on the same captured ordinary-search trajectory. It does not alter production selection defaults.

## Verify the archived evidence

From any checkout location, run:

```sh
python3 research/accuracy_constrained_selection_20261205/source/verify_evidence.py
```

The default verifier is read-only. It checks the additive SHA-256 manifest first, reconstructs the frozen selectors from the saved search outputs, independently recomputes held-out scores and source-domain checks, and recomputes all paired labels. To intentionally regenerate the manifest after an evidence maintenance change, use the explicit `--write-manifest` option.

## Reproduce the synthetic capture qualification

The qualification used `0.41 + 0.33*sin(0.73*x)` on 31 training and 32 held-out rows. The instrumented adapter is in `source/capture_adapter.cpp`; the bounded dispatcher and commands are in `source/bounded_dispatch.py`. The `qualification/frozen-v3` package records the completed 100-second run and a forced outer timeout. The timeout had empty stdout, but its atomic snapshot was consumed by freeze, score, and aggregate stages. `qualification/frozen-v2` and v1 preserve earlier failed rehearsal attempts.

The public generation-snapshot callback writes the best-so-far candidate and currently committed candidate set atomically at generation boundaries. Returning true requests a clean stop after that boundary. In ordinary use the callback is unset, preserving the existing default behavior. Qualification and the regression in `tests/symbolic_regression.cpp` check the callback path.

## Prospective protocol and results

See `plan/study-plan.json` for the frozen tasks, inputs, seeds, order, thresholds, tie breaks, and work limits. `plan/freeze-record.json` and `plan/bounded-program.json` bind the frozen package. Per-seed scores and equations are in `results/SCORECARD.md` and `results/scorecard.csv`; the detailed report is `results/REPORT.md`.

The primary endpoint was met in 5/8 pairs: all four rational-task pairs and one mixed-task pair returned a strict-accuracy model with fewer nodes than lowest training loss while preserving held-out recovery at 1e-6. Lowest-loss recovered in 8/8. One mixed-task trajectory had no qualifying strict model. The retrospective re-selection of two saved PR #103 trajectories is reported separately and is not included in the prospective denominator.

`results/capture-metadata-correction.json` explains that the historical snapshot `generation` field records the best model's discovery generation; `published_generations` in the saved stdout is the final committed generation count. Original snapshots are unchanged.

## Evidence limitations

The first bounded target freeze invocation failed with `NameError: select is not defined`. Its receipt and output are retained. The corrected offline post-processing froze and scored the same saved candidates; it performed no new target search or fit. The original assessor bytes identified by the target package's runtime hash are unavailable, so live `verify-program` cannot be claimed for that package. Its historical assessor hash and failed verification context are retained in the plan and run receipts. The additive offline verifier uses the clearly identified v2 assessor and does not rewrite historical records.

The complete historical process ledgers and their study snapshots are under `results/ledger-snapshot/`; qualification ledgers and all bounded receipts are preserved beside their frozen package versions.
