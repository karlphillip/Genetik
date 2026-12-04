# Three-framework autonomous symbolic discovery benchmark

Prospective benchmark from merged main `33bf45cccde780ce71c7a644196598e1826d54c0`. The frozen package compares Genetik ordinary search, PySR, and PyOperon on five new tasks, four paired seeds per task, with one CPU and a 120-second process-tree deadline. Search stops are requested by 100 seconds from process launch to reserve time for equation export. The deterministic Genetik rational fitter is a separate control on the two rational-related tasks.

- `plan/study-protocol.json` freezes task IDs, data hashes, paired seeds, run order, versions, configurations, metric, paired decision rule, cache policy, and the complete 70-slot plan.
- `plan/bounded-program.json` and `frozen-program/` use the persistent bounded-process ledger `three-framework-symbolic-benchmark-20261203-v1` for synthetic qualification, 60 searches, two controls, freeze, held-out scoring, aggregation, and package verification.
- `inputs/` contains training/held-out splits plus a separate synthetic capture/scoring fixture. Only the preflight run configs point at that synthetic CSV.
- `outputs/raw` stores per-run PySR native output directories. Bounded receipts and captured stdout/stderr are under `frozen-program/runs/`.
- `source/assess.py` is the independent target-aware scorer. Search adapters receive training paths only. The training-selected equation records are frozen before scoring reads held-out files.
- `results/` contains the derived scorecard, recovery and paired tables, additive hashes, and the cumulative study-ledger snapshot.

The `source/campaign.py` driver executes the frozen phases in order. It refuses to launch any target until all three real synthetic framework commands pass the independent public-prediction check. In the recorded execution, all four qualification invocations were charged, the scorer failed closed, and no target or control ran. See `results/SCORECARD.md` and `logs/preflight/README.md`. A failed launch consumes its slot and is never retried. Protocol and input hashes are checked by the bounded runner at every invocation.

This study preserves the closed three-framework screen in `research/three_framework_benchmark_20261201/` unchanged.
