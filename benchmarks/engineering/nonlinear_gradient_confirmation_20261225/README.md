# Does a tighter LM gradient stop generalize?

This branch contains the independently reproduced archived audit and the
completed, frozen fresh comparison. See [the full report](REPORT.md),
[pre-execution plan](PLAN.md) and [accounting](ACCOUNTING.md). Main base is
`28e9be6b5f930e6ea876e6fa4800df934cc769fb`. No production setting changed.

## What the archive establishes

I joined the 316 driver outputs to all 632 fit records by seed, variant, generation, rank and selected expression. The two starting scores and their ordered generation/rank keys were identical between variants. All 79 winning keys and their operator trees stayed the same in all four variants. Tree comparison erases signed literal values. The audit checks the stored independent score rows and disjoint witness bounds. It does not recompute the interval enclosures or regenerate any dataset.

| Setting | All three splits at 1e-12 | At 1e-24 | At 1e-24 and valid on boundary probes | At 1e-28 | Loss attempts |
|---|---:|---:|---:|---:|---:|
| Base | 60 | 4 | 4 | 0 | 6,838 |
| Gradient | 60 | 59 | 58 | 34 | 7,313 |
| Step | 60 | 4 | 4 | 0 | 6,998 |
| Both | 60 | 59 | 58 | 35 | 7,652 |

All 60 baseline winners passing 1e-12 stopped at gradient tolerance. Of the 55 newly passing 1e-24 with gradient-only, 49 stopped at the tighter gradient tolerance and six at the step tolerance. Tightening both bought one extra 1e-28 hit. Across 79 observations, the gradient-only setting added 6.95% more loss attempts than base. The numerical hit count at the original 1e-12 criterion was unchanged. All 316 selected expressions have counterexamples.

The original 2026129401 remains absent. Exponential-product IDs 2026129501 and 2026129513 failed the boundary probes in every variant. ID 2026129513 achieved a worst-split numerical MSE of about 1.43e-29 with the tighter gradient while retaining division by zero at x1 = 0. Counting only hits valid at the checked boundary points gives 54 additional 1e-24 hits. This is a supplementary diagnostic. Validity at finitely many points cannot establish validity everywhere.

## Timing and arithmetic details

The driver stderr timer called driver_process_cpu_s in the published ledger starts after argument handling and ends before the final split scoring and output loop. The per-policy timer covers a smaller interval. The corresponding summed gradient/base ratios are 2.414761 / 2.389619 = 1.011 and 1.723353 / 1.674090 = 1.029. Neither captures the complete search. Parent-measured child CPU is absent on some retained records. The new screen collects parent-observed user plus system CPU for each complete child.

In 15 winners per variant the optimizer finish MSE and the separately computed training MSE differed by up to four units of the training score's last place. The selected expression matched exactly. No reported threshold classification changed. The audit retains this discrepancy and requires exact equality between the native split scores and the stored rescore rows.

## Reproduction

Set R to benchmarks/engineering/nonlinear_coefficient_tolerance_20261225 inside a checkout of [the replay](https://github.com/karlphillip/Genetik/tree/eacb10ba445b04a2463d6d200517d5722959c8cb/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225), and D to this directory.

    python3 -B "$D/audit.py" "$R" | cmp - "$D/audit.json"
    python3 -B "$D/test_confirmation.py"

`build.sh` verifies the three pinned source commits and builds the strict-FP
programs. `screen.py` runs the frozen 72-ID schedule. `postrun.sh` independently
scores each emitted winner, runs the same native boundary checks, applies the
pinned interval counterexample checker, and makes the paired analysis. The
full outputs are preserved in `results/fresh-screen-20261225.tar.gz`; the
expanded directory is retained locally and excluded from the git tree to keep
the repository diff manageable. `results/per-run-analysis.jsonl` and
`results/analysis-summary.json` are the convenient summaries. See
`SOURCE_SHA256SUMS`, `EXECUTABLE_SHA256SUMS` and `results/RAW_SHA256SUMS`.

Four post-processing/reporting defects were found and corrected after the
screen; none required a search, fitting or candidate change to be rerun. Their
failed invocations are retained in `process-accounting.jsonl` and explained
in `ACCOUNTING.md`.
