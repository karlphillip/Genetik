# Same-trajectory complexity screen

This evidence-only study starts from Genetik `73fad6ee1d56e66ca7af0c5bc5a4502f280caf6a`. It compares the ordinary minimum-training-loss candidate to the simplest valid candidate that meets a frozen normalized training RMSE ceiling of 0.01, selected from the exact same already-scored public best-seen/final-Pareto set. Complexity is `Expression::nodeCount`; ties in simplicity use lower training MSE then canonical expression. A missing qualifier is reported as unavailable. Selection adds no fitting or prediction work.

The protocol, target data, hashes, configurations, bounded receipts, raw stdout/stderr, frozen selector records, and assessment are in `plan/`, `inputs/`, `frozen/`, and `results/`. The report is `results/REPORT.md` (also rendered as `results/SCORECARD.md`). The two targets and all split details are recorded in the frozen study plan. Held-out rows were read only after the two selections per trajectory had been frozen.

The exact Release adapter used for the runs is retained as `binaries/search_adapter.gz` so the evidence tree does not contain an executable in the source tree. Its uncompressed SHA-256 is `8a4cd752f0ae2f640d06aa033571afc6f1e321f47258b18c6d4bd74d3b5c5919`. To restore it for inspection or qualification, run `gzip -dc binaries/search_adapter.gz > /tmp/genetik-simplicity-adapter`, `chmod +x /tmp/genetik-simplicity-adapter`, then verify `sha256sum /tmp/genetik-simplicity-adapter` against that value before executing it.

Six of eight search processes timed out before producing an equation. Their launches and charges remain in the campaign ledger. This makes six pairs incomplete, not failures replaced by later runs. For the two captured trajectories, the smaller candidate had worse held-out error and did not meet 1e-6 recovery; the lowest-loss candidate did. See the report for the exact equations and measures.

Run the read-only offline verifier from the repository root:

```sh
python3 research/simpler_equation_selection_20261205/source/verify_evidence.py
```

The verifier checks the committed additive checksum manifest, receipts and stdout hashes, frozen training-only selections, independent held-out scores, domain results, and paired labels. It does not launch a search or rewrite evidence. Manifest regeneration is a separate explicit maintenance operation:

```sh
python3 research/simpler_equation_selection_20261205/source/verify_evidence.py --write-manifest
```

`frozen/program.json` has the original protocol SHA and the campaign ledger charges are in the frozen package. The bounded package completed all eight search invocations but its originally planned post-search command could not consume empty stdout from timeout receipts; the selector freeze and independent score were therefore performed as additive offline stages. No target was rerun.
