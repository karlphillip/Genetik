# Synthetic qualification receipts

Four frozen-package invocations ran before the target gate. Their raw receipts and output streams are in `../../frozen-program/runs/`. The ledger snapshot and derived accounting are in `../../results/ledger-snapshot.json` and `../../results/SCORECARD.md`.

Observed recoverable adapter issue: `source/run_operon.py` passes a floating-point `max_time` to the pinned PyOperon `GeneticAlgorithmConfig`, whose installed binding requires an integer. The preflight scorer correctly failed closed because the framework rows had no exported model. Genetik and PySR were interrupted by the 3-second isolated supervisor CPU allowance before the qualified outer deadline. No source or frozen protocol repair was made after these receipts, no invocation was retried, and the 60-target gate remained closed.
