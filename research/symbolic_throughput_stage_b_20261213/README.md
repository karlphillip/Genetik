# Symbolic-throughput Stage B archive and verification

This evidence-only record reconciles the synthetic Stage B campaign on source revision `b0870952d5bf55f90b11585851592aa8a2b547c9` under protocol SHA-256 `80e85b25ce8acea922804a94e562639152e856e0c4ff2d48616a2772edc9301c`.

- Main report: [`REPORT.md`](REPORT.md).
- Reproducible, path-free, losslessly compressed output/receipt capsule: [`evidence/`](evidence/).
- Offline verification and retained-archive adapter: [`verify_evidence.py`](verify_evidence.py).
- Search/profile source and original checker: [`source/`](source/).

Run the public capsule checks with `python3 -B research/symbolic_throughput_stage_b_20261213/verify_evidence.py`. To replay the raw canonical ledger and receipts, also supply `--study-root`, `--source-dir` and `--repo-root` as shown in the report. That second replay is read-only. It requires the separately retained `Genetik-data/research-runs/symbolic-throughput-stage-b-20261213` archive and canonical user-state ledger. The public capsule deliberately omits absolute paths, credentials, raw private-path-bearing receipt bytes and the raw canonical ledger payload; it records their SHA-256 bindings.

No builds, benchmarks, searches, solver calls or new scientific measurements are performed by verification.
