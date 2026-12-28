# Nonlinear identity audit

This engineering investigation is based on Genetik main `64aa0f9` and the
pinned reference audit branch commit `8e2d4380cef37f03a0f779c33ce574883cdd6a10`.
The original archived audit source and outputs are preserved verbatim under
`results/archive-reproduction/source/`; the prospective frozen rules are in
`FROZEN_PROTOCOL.md`. Full diagnosis, numerical outcomes and qualification
decision are in `JETSON_REPORT.md`.

The archived audit replay matched on this Jetson. The prospective 240-ID
training-only policy screen was executed once, but two fit expressions were
lost by runner defects and were not retried. The other 238 frozen fit outputs
were reused for policy finalization. The report therefore marks the formal
decision incomplete even though the retained exact-identity comparison is
strong. This is not a production feature proposal.

## Verify the archived investigation

From this directory, verify the preserved reference source and tests:

```bash
(cd results/archive-reproduction/source && sha256sum --strict -c SHA256SUMS)
python3 -B test_audit.py
```

The full archived replay command is in
`results/archive-reproduction/source/README.md`. It uses the two pinned
predecessor commits and writes only to a new scratch directory.

## Build and verify this screen

```bash
OUT=$(mktemp -d)
./build.sh "$OUT"
GENETIK_FIXTURES="$OUT/fixtures" python3 -B test_protocol.py
python3 -B test_audit.py
```

The training decision ledger at
`results/fresh/training_decisions.jsonl` was committed before assessment.
Per-ID identity, binary64 and three-split accuracy evidence is in
`results/fresh/per_id.jsonl`; aggregate tables are in `summary.json`.
`raw-harness-v1.jsonl` is preserved to show the original field-splitting
defect. `finalize_training.py` repairs only those persisted fit outputs and
never calls the solver. `score_frozen.py` performs post-decision scoring;
`summarize_results.py` aggregates an already-created per-ID file without
rerunning scoring. The two missing IDs are intentionally not reconstructed.

All fresh results are public synthetic records. No sealed observations,
competitive campaigns, production edits, PR or merge were involved.
