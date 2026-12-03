# Prospective rational initializer comparison

This evidence package compares two training-only reserved-initializer arms on
new pole-free rational and rational-plus-sine tasks. The frozen protocol used
16 target searches from base `50abb468c340b9ee8873f94ddfb3ef548281ace0`.

- [Study report](results/REPORT.md)
- [Per-run scorecard](results/scorecard.csv)
- [Paired outcomes](results/paired-outcomes.csv)
- [Frozen protocol](plan/frozen-study-plan.json)
- [Bounded run package](frozen/)
- [Read-only verifier](source/verify_evidence.py)

The preceding invalidated 26-search study remains closed in its separate
worktree and ledger. This package preserves its closure and evidence hashes
as provenance and does not combine its observations with this campaign.

Run the verifier from the repository root with:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 research/rational_initializer_selected_model_prospective_20261203/source/verify_evidence.py
```

The verifier reads committed artifacts only; it does not regenerate manifests,
run models, or modify evidence. Manifest generation is a separate explicit
maintenance operation: `source/freeze_evidence_manifest.py`. The execution
worktree can also run `scripts/research_execution.py verify-program` against the
frozen package while its pinned absolute-path runtime files are available.
