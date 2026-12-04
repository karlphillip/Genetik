# Time-matched rational-initializer search study

Evidence-only prospective comparison of ordinary Genetik symbolic search and the same public search with the training-only rational initializer enabled. Base SHA is recorded in `plan/study-plan.json`. No production behavior or defaults changed.

- [Report](results/REPORT.md)
- [Per-pair scorecard](results/SCORECARD.md)
- [Per-run CSV](results/scorecard.csv)
- [Paired outcomes CSV](results/paired-outcomes.csv)
- [Offline assessment JSON](results/assessment.json)
- [Frozen protocol and run order](plan/study-plan.json)
- [Frozen bounded program and receipts](frozen/)
- [Synthetic timing qualification packages](rehearsal/)
- [Build and verification](BUILD-RECIPE.md)

The search adapter reads training rows only. A bounded freeze stage saved the offered seed and final winner before held-out assessment. The read-only verifier checks the evidence manifest first, then independently recomputes all scores and paired outcomes.

Manifest regeneration is an explicit maintenance operation: `python3 research/rational_seeded_time_matched_20261204/source/write_manifest.py --write`.
