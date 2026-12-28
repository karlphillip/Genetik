# Reproduction

From a checkout containing the pinned source and evidence objects:

```bash
git fetch origin investigation/coefficient-resource-contracts-20261228 \
  investigation/nonlinear-pooled-confirmation-20261228 \
  investigation/native-coefficient-reconstruction-20261228 \
  investigation/native-coefficient-portability-results-20261228
git worktree add --detach /tmp/genetik-coefficient-resource-contracts \
  d8ff9e7400e6a340569b5aaf5447e6b0a3cf0224
cd /tmp/genetik-coefficient-resource-contracts
cd benchmarks/engineering/coefficient_resource_contracts_20261228
sha256sum --strict -c SHA256SUMS --quiet
time timeout 900 bash verify.sh
time ASAN_OPTIONS=detect_leaks=0 timeout 480 bash instrumentation.sh \
  "$PWD/../../../build/benchmarks/sanitized"
```

`verify.sh` only rebuilds contract/test executables and replays saved
incumbents. It uses no `solve`/search command and no new training or
assessment rows. The three deterministic summaries are preserved under
`evidence/`; `previous.log`, `revised.log`, and `replay.log` retain the
reported output. Use the same strict Release flags and sanitizer flags in
the pinned README for meaningful cross-host comparisons.

`SOURCE_REVIEW.md` records the separate read-only review and its resource
contract conclusion. `SHA256SUMS` verifies this sanitized package.
