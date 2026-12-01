# Three-framework symbolic search screen

This evidence package compares ordinary Genetik symbolic search, PySR, and PyOperon on two newly generated noiseless tasks. It includes a separately costed Genetik rational fitter for each task. Target execution was held until the protocol and assessor were committed and hashed.

- `plan/study-protocol.json` freezes task IDs, split hashes, seeds, versions, operators, fitting/search limits, order, and scoring decisions.
- `plan/freeze-record.json` pins the exact assessor and adapter sources, data, environments, protocol commit, and binary.
- `inputs/` contains training and held-out CSVs. Search runners receive only the training CSV path.
- `outputs/raw/` holds bounded process receipts, stdout/stderr, and model exports. `outputs/frozen-winners.jsonl` is frozen before `outputs/assessment.jsonl` is generated.
- `source/` holds the task generator, actual adapters, supervisor runner, export verifier, and independent assessor.
- `logs/preflight/` preserves successful and failed neutral synthetic rehearsals.

Reproduce the 20-second internal stops under the D7 single-core/120-second process supervisor with `python3 research/three_framework_benchmark_20261201/source/run_screen.py`. The runner checks frozen source and input hashes before launching any process. Run the independent assessment only after `frozen-winners.jsonl` and its SHA file exist.
