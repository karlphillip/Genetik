# Reproduction

All comparisons use only fixed engineering inputs already present in the pinned handoff and x86 fixture records. Do not run the archived 768-case training schedule.

```bash
set -euo pipefail
export LC_ALL=C
unset PYTHONOPTIMIZE
git fetch --no-tags origin main
git fetch --no-tags origin investigation/intercept-retry-api-bridge-20261230
git fetch --no-tags origin investigation/intercept-retry-confirmation-arm64-20261230
handoff=0153fdb36ac2c8c96832b27be72aa8443acc64f5
ref=f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93
git cat-file -e "$handoff^{commit}"
git cat-file -e "$ref^{commit}"
# In a fresh worktree at the exact handoff SHA, set RUN to a new durable path.
RUN=/absolute/fresh/results/path
mkdir "$RUN"
old=benchmarks/engineering/intercept_retry_confirmation_arm64_20261230
d=benchmarks/engineering/intercept_retry_api_bridge_20261230
mkdir -p build/benchmarks
scratch=$(mktemp -d "$PWD/build/benchmarks/archived-records.XXXXXXXX")
for f in training.jsonl scores.jsonl; do git cat-file blob "$ref:$old/results/$f" > "$scratch/$f"; done
python3 -B "$d/inspect_panel.py" "$scratch" > "$RUN/attribution.json"
timeout 1200 bash "$d/qualify.sh" "$RUN/parity" > "$RUN/local-run.log" 2>&1
(cd "$RUN/parity" && sha256sum --strict -c SHA256SUMS)
```

The supplied script can stop at its 120-second sanitizer contract timeout on ARM64. Preserve that failure. The extended leak-disabled contract run and per-retry timeout record in this report are separate engineering results; do not rerun the Release comparisons. Cross-architecture analysis can be repeated without execution:

```bash
python3 -B benchmarks/engineering/intercept_retry_api_bridge_arm64_20261230/cross_arch.py \
  /path/to/arm64/parity \
  /path/to/pinned-handoff/benchmarks/engineering/intercept_retry_api_bridge_20261230/x86_64
```
