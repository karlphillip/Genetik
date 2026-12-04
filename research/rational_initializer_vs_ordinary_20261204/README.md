# Rational initializer vs ordinary symbolic search

This evidence-only study compares the current public symbolic search API with its training-only rational initializer disabled and enabled. It begins at merged #100 main (`267ffb1f4ea5859f6779df3d8ebdb46cdc679475`) and changes no production code or defaults.

- [Study report](results/REPORT.md)
- [Per-pair scorecard](results/SCORECARD.md)
- [Per-run CSV](results/scorecard.csv)
- [Paired outcomes CSV](results/paired-outcomes.csv)
- [Offline assessment JSON](results/assessment.json)
- [Frozen protocol and run order](plan/study-plan.json)
- [Frozen bounded program and receipts](frozen/)
- [Synthetic qualification packages](rehearsal/)

Run the read-only evidence verifier with:

```sh
python3 research/rational_initializer_vs_ordinary_20261204/source/verify_evidence.py
```

The target data generator is kept in `source/generate_inputs.py`. Search invocations read only the task training CSV. A separate bounded freeze stage captures all winner outputs before either held-out scoring stage.

The exact compiled search executable is archived as `binaries/genetik-search.gz`; see [BUILD-RECIPE.md](BUILD-RECIPE.md) for extraction and verification. `EVIDENCE-SHA256SUMS` covers the frozen package, synthetic rehearsal attempts, target datasets, receipts, scores, reports, and scripts. Regenerate it only with the explicit maintenance command `python3 research/rational_initializer_vs_ordinary_20261204/source/write_manifest.py`.
