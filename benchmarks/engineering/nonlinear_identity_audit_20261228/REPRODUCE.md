# Reproduction and verification

Run from this directory. Do not invoke `run_policies.py` against the frozen
IDs: the 240 fit calls have already been spent, and two expression records are
intentionally unrecoverable without violating the no-retry rule.

## Verify the archived audit

```bash
cd results/archive-reproduction/source
sha256sum --strict -c SHA256SUMS
python3 -B test_audit.py
# The archived full replay command is recorded in this directory's README.md.
```

The original archived files are preserved at the pinned digest. During the
Jetson replay, its newly generated `results/` compared equal with `diff -qr`.

## Verify the frozen study artifacts

From the top of the repository:

```bash
D=benchmarks/engineering/nonlinear_identity_audit_20261228
OUT=$(mktemp -d)
"$D/build.sh" "$OUT"
GENETIK_FIXTURES="$OUT/fixtures" python3 -B "$D/test_protocol.py"
python3 -B "$D/test_audit.py"
python3 -B "$D/verify_inputs.py" "$OUT/fixtures" "$D/results/fresh/per_id.jsonl"
```

The last command deterministically regenerates only the public training byte
streams to check their recorded hashes; it launches no solver. To reproduce
the policy finalization from existing fit output without fitting again, use a
new output path:

```bash
python3 -B "$D/finalize_training.py" "$OUT/fixtures" \
  "$D/results/fresh/raw-harness-v1.jsonl" "$OUT/repaired-238.jsonl"
```

The output covers IDs 2..239. IDs 0 and 1 remain missing-output failures.
The exact 240-row ledger is `results/fresh/training_decisions.jsonl`. The
post-decision scorer is in `score_frozen.py`; already produced results are
preserved in `results/fresh/per_id.jsonl`, and the aggregation-only command is:

```bash
python3 -B "$D/summarize_results.py" \
  "$D/results/fresh/per_id.jsonl" "$D/results/fresh/training_decisions.jsonl" \
  "$OUT/summary.json" \
  benchmarks/engineering/nonlinear_identity_audit_20261228/witness.py
```

`fixtures` uses the strict C++20 scalar flags from `build.sh`. The trained
candidate binary path is deliberately absent from the scorer's input; score
selection consumes only training rows and expression text. Assessment commands
are only run after the training decision ledger commit.
