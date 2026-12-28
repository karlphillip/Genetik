# Run integrity notes

The frozen IDs 0 and 1 each received exactly one `fitNonlinearPair()` call,
but two runner defects prevented persistence of their returned expression:
ID 0 encountered a short parse-rejection TSV row; ID 1 encountered a field
split that joined `maxFeatures` to the expression before proposal generation.
Neither ID was retried. The raw malformed decisions for IDs 2..239 are kept in
`results/fresh/raw-harness-v1.jsonl`. A deterministic training-only repair
split the already persisted work counter and expression and completed the
frozen policies from those 238 existing fits without refitting. All 240 IDs
are present in `training_decisions.jsonl`; IDs 0 and 1 are misses for all arms.
The two missing fit CPU records are reported unknown, not imputed.

This is an incomplete engineering execution because two original candidate
outputs and their exact costs could not be retained. No score, law text,
held-out samples, or family labels were accessed by the fitting/repair path.
Assessment begins only after the complete 240-row training decision ledger is
committed.
