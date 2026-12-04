# Three-framework autonomous discovery benchmark

This study compares Genetik, PySR, and PyOperon on five noiseless task families with four shared seeds and includes two separately costed Genetik rational controls. The base is `8a502dad3ce5c2796ab1ff84624e1173adefe296`. The target campaign is admitted only after the frozen program's synthetic phase passes.

Final results and the evidence-based recommendation are in [REPORT.md](REPORT.md); the corrected complete per-seed scorecard is [results/final-v13/SCORECARD.md](results/final-v13/SCORECARD.md). It reconciles original PySR capture timing, repairs numeric sine evaluation, and discloses PyOperon prediction-vector differences. The v12 assessment and its checksums remain preserved as historical output at [results/final-v12/DERIVED-SHA256SUMS](results/final-v12/DERIVED-SHA256SUMS). The v13 additive checksums and read-only verifier are in [results/final-v13/ADDITIVE-SHA256SUMS](results/final-v13/ADDITIVE-SHA256SUMS). Cumulative CPU and wall charges across rehearsal, campaign, controls, and offline finalization are reconciled in [CUMULATIVE-CHARGES.json](CUMULATIVE-CHARGES.json).

The protocol and charge plan are in `plan/study-protocol.json`; frozen hashes and environment pins are in `plan/freeze-record.json`. The executable allowlist and write-once ledger are in `frozen-program/`. Synthetic qualification and accounting are summarized in `PRETARGET-QUALIFICATION.md`.

All search adapters receive training CSVs only. Winner freezing and held-out assessment occur in later bounded phases. An on-time durable PySR HOF winner may remain available after the search process times out; late, partial, or absent files remain missing. The scorer derives input arity/order from the frozen CSV schema.

Campaign commands from the worktree root:

```sh
python3 research/three_framework_benchmark_20261204/source/campaign.py \
  --protocol-dir research/three_framework_benchmark_20261204/frozen-program --phase preflight
python3 research/three_framework_benchmark_20261204/source/campaign.py \
  --protocol-dir research/three_framework_benchmark_20261204/frozen-program --phase target
python3 research/three_framework_benchmark_20261204/source/campaign.py \
  --protocol-dir research/three_framework_benchmark_20261204/frozen-program --phase final
python3 scripts/research_execution.py verify-program \
  --protocol-dir research/three_framework_benchmark_20261204/frozen-program
```

The default v13 offline verification is read-only and works from a relocated clean checkout: `python3 research/three_framework_benchmark_20261204/source/verify_postrun_v13.py`. It resolves saved absolute scorer paths relative to the checked-out study directory, verifies manifests before assessment, and prints JSON to stdout. Writing a result file is opt-in with `--write-report PATH`. PySR recovered 10/20 planned runs; conditional on its 16 available equations the rate is 10/16.
