# Pooled nonlinear coefficient reconstruction

Use a fresh output directory under the existing Genetik-data root.
The prospective protocol is in [PROTOCOL.md](PROTOCOL.md). Run from the
repository root. Preserve any incomplete directory and do not retry an ID.

```bash
set -euo pipefail
src=benchmarks/engineering/nonlinear_pooled_confirmation_20261228
bin="$PWD/build/benchmarks/pooled"
out="${GENETIK_DATA_ROOT:?}/pooled-identity-106000000-$(uname -m)"
git rev-parse HEAD
g++ --version
python3 --version
cd "$src"
sha256sum --strict -c SHA256SUMS
timeout 150 bash build.sh "$bin"
export GENETIK_FIXTURES="$bin/fixtures"
timeout 60 python3 -B -m unittest -v test_audit test_runner test_pool
timeout 600 python3 -B confirm.py train "$GENETIK_FIXTURES" "$out"
sha256sum "$out"/{freeze.json,training.jsonl}
timeout 600 python3 -B confirm.py score "$GENETIK_FIXTURES" "$out"
timeout 600 python3 -B confirm.py verify "$GENETIK_FIXTURES" "$out"
python3 -B audit_results.py "$out" "$out/records.json.gz"
python3 -B audit_results.py "$out/records.json.gz"
```

The check in prior_check.py uses the earlier benchmark directory
benchmarks/engineering/nonlinear_identity_confirmation_20261228 from the
ARM64 branch at 0c6f78e830887df4849b408e1e43e1d2cdf3441c as argument one
and its evidence subdirectory as argument two. It checks eight input files
against arm64_input.sha256, recomputes policy choices from both hosts'
training scores and compares proof outcomes. Both hosts selected the same
source, expression and proof outcome across the earlier 240 + 48 records.
No new training command needs those historical files.

The shared training runner, generator, canonicalizer, proposals, one-sided
interval checker and tests derive from the earlier study
4030aa95395307ec86fe2a353953e6875816f124. These scripts need only C++20,
Python 3.12 and ordinary Linux command-line tools. No external service,
installed library or production algorithm change is required.
