# Reproduction

This evidence was produced on ARM64 from handoff `6d5c250fef8d1a73b0f2fc90fb2b35ee88ab8641` (parent/production base `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`). Do not run the archived 164-output suite or 768-case scientific experiment for this qualification.

```bash
set -euo pipefail
export LC_ALL=C CXX=g++
unset PYTHONOPTIMIZE
git fetch --no-tags origin main \
  investigation/intercept-retry-api-bridge-20261230 \
  investigation/intercept-retry-api-bridge-arm64-20261230 \
  investigation/intercept-retry-confirmation-arm64-20261230
for ref in \
  7f9e845780d1c9442822dccf1d1a2b0dedd38aab \
  0153fdb36ac2c8c96832b27be72aa8443acc64f5 \
  df0ee350768b489efc153a8e54ac32176a1e4c34 \
  f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93
do
  git cat-file -e "$ref^{commit}"
done

python3 -B benchmarks/engineering/composition_contracts_20261230/test_retries.py
RUN=/absolute/path/on/durable-storage/a-new-empty-leaf
bash benchmarks/engineering/composition_contracts_20261230/qualify.sh "$RUN"
(cd "$RUN" && sha256sum --check --quiet --strict SHA256SUMS)
cat "$RUN/status.tsv" "$RUN/verdict.txt"
```

The script compiles the original and revised workers, compares only cases `141900100` and `141900201` against the pinned architecture-specific records, then runs the linked Release contracts, focused Release and ASan/UBSan limit/edge/concurrency cases, and a separate TSan concurrency case. Each child has its unchanged 900-second CPU and 1,200-second elapsed limit. The result is expected to return nonzero when a required comparison/check does not complete; retain all per-child output and do not retry under a larger allowance.

Published `qualification/` contains the sanitized records and its source-time `SHA256SUMS`. The outer stderr PID has been redacted in the published copy; the diagnostic text and exit status are retained.
