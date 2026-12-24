#!/bin/bash
# Invoke from the repo root on an isolated branch after fetching the results.
set -euo pipefail
d=benchmarks/engineering/nonlinear_full_pool_replay_20261224
rev=38fa9372c116c5ec075289b4bb9b19150631d618
archive=benchmarks/engineering/nonlinear_refit_budget_20261224
mkdir -p build/benchmarks
tmp=$(mktemp -d build/benchmarks/full-pool.XXXXXXXX)
echo "$tmp"
git archive "$rev" genetik "$archive/fresh/traces" | tar -xf - -C "$tmp"
src="$tmp/$archive/fresh"
for f in assembly_source.cpp assembly_refine.cpp probe_fresh.cpp pair_screen.cpp witness.py all-pair-slots.tsv \
         results/witness-inputs.jsonl refit-chunks/all-refits.tsv results/outside-assessment.tsv; do
    git show "$rev:$archive/fresh/$f" > "$src/${f##*/}"
done
git show "$rev:$archive/archive-replay/timing.tsv" > "$src/timing.tsv"
(cd "$src" && sha256sum --strict -c "$OLDPWD/$d/inputs.sha256")
timeout 900s bash "$d/run.sh" "$src" "$tmp/genetik" "$tmp/work"
