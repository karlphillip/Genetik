# Nonlinear identity confirmation

This benchmark tests whether a training-only coefficient proposal can recover
the exact generating expression as a real function when the public fitter
already returns a usable structure. The comparison and thresholds are fixed
in [PROTOCOL.md](PROTOCOL.md). All modules use the standard library.
The prior screen and this benchmark share no fitted records.

## Previous records

The earlier [investigation](https://github.com/karlphillip/Genetik/tree/ca5a936766a6b514632fe6f6138c2a64ef62eb9f/benchmarks/engineering/nonlinear_identity_audit_20261228)
remains incomplete. The [recount](previous.json) compares all 238 saved raw
fits to their repaired work fields and chosen expressions, regenerates
proposals and rechecks the restricted proofs or counterexamples. On the
primary panel it finds 84 wins, zero losses, ten observed ties and two
unavailable comparisons against each of A and Z. Among R's 88 proofs,
47 matched every training prediction bit. Both old missing IDs stay unknown.
To replay this part only, run the following from the benchmark directory
with the prior evidence commit available locally.

```bash
set -euo pipefail
scratch=$(mktemp -d)
old=benchmarks/engineering/nonlinear_identity_audit_20261228/results/fresh
for f in per_id raw-harness-v1 training_decisions; do
  git show "ca5a936766a6b514632fe6f6138c2a64ef62eb9f:$old/$f.jsonl" > "$scratch/$f.jsonl"
done
python3 -B audit_previous.py "$scratch" | diff -u previous.json -
```

## Reproduction on a fresh host

From a clean checkout of the pinned harness revision, set GENETIK_DATA_ROOT
to the existing durable data directory and run from the repository root.
Use the named output once. Keep any partial directory untouched.

```bash
set -euo pipefail
src=benchmarks/engineering/nonlinear_identity_confirmation_20261228
bin="$PWD/build/benchmarks/identity"
out="${GENETIK_DATA_ROOT:?}/nonlinear-confirmation-96000000-$(uname -m)"
git rev-parse HEAD
g++ --version
python3 --version
cd "$src"
sha256sum --strict -c SHA256SUMS
timeout 150 bash build.sh "$bin"
export GENETIK_FIXTURES="$bin/fixtures"
timeout 60 python3 -B -m unittest -v test_audit test_runner
timeout 600 python3 -B confirm.py train "$GENETIK_FIXTURES" "$out"
sha256sum "$out"/{freeze.json,training.jsonl}
timeout 600 python3 -B confirm.py score "$GENETIK_FIXTURES" "$out"
timeout 600 python3 -B confirm.py verify "$GENETIK_FIXTURES" "$out"
```

The train stage never asks for target metadata or assessment observations.
The score and verify stages do not fit. They require the original executable,
recompute the training inputs and decisions, and check full coverage before
accessing assessment. A duplicate training run at the same path fails.
Training produces one request, a raw fit receipt in hex and one decision per
ID, a combined training file and its hash. Score adds per_id.jsonl and
summary.json. Stage costs are in train.json and score.json. Verify compares
both assessment outputs byte for byte and prints its own timing.

The archive's canonical.py, proposals.py, witness.py and test_audit.py are
copied unchanged. The one-sided interval checker uses integer enclosures at
192 fractional bits and finite supported input points. Only a disjoint
enclosure disproves equality. Finite probes alone do not prove equality.
