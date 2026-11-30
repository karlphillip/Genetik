# Offset sinusoid fallback confirmation

This evidence-only study compares ordinary serial Levenberg–Marquardt with the same search configuration enabling `rankAwareFallback` on two noiseless sinusoid tasks, one with a vertical offset. The frozen protocol is bound to base commit `d7a97b83d9a3f1fdbc6cf84029108c97ceb0b82c` (the PR #83 merge).

The prospective protocol, generator inputs, selected-winner hashes, package receipts, held-out scores, independent assessment, and full scorecard are retained in [`evidence/v1`](evidence/v1). The two-bundle synthetic package rehearsal is retained in [`evidence/synthetic-rehearsal-v1`](evidence/synthetic-rehearsal-v1).

See [`evidence/v1/scorecard.md`](evidence/v1/scorecard.md) for the 16-run scorecard and [`evidence/v1/study-protocol.json`](evidence/v1/study-protocol.json) for the pre-run design record. The generator and independent assessor are [`prepare.py`](prepare.py) and [`assess_targets.py`](assess_targets.py).

This PR changes no production defaults. It records research evidence only; merge is left for separate approval.
