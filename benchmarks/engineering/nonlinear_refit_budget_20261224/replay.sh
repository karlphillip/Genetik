#!/bin/bash
# From the repository root, after fetching the input branch. No checkout changes.
set -euo pipefail
d=benchmarks/engineering/nonlinear_refit_budget_20261224
rev=8d87eda0c5a0c77c2ee8347f843b9702f11a2001
base=28e9be6b5f930e6ea876e6fa4800df934cc769fb
src=benchmarks/engineering/variable_projection_assembly_20261224
mkdir -p build/benchmarks
out=$(mktemp -d build/benchmarks/nonlinear-refit.XXXXXXXX)
echo "Replay directory $out"
git archive "$base" genetik | tar -xf - -C "$out"
git show "$rev:$src/assembly_refine.cpp" > "$out/assembly_refine.cpp"
git show "$rev:benchmarks/engineering/assembly_pair_audit_20261224/trials.tsv" > "$out/trials.tsv"
git show "$base:benchmarks/engineering/equation_discovery_20261221/equation_witness/witness.py" > "$out/witness.py"
mkdir "$out/results"
for name in batch-results d-steps final-results frozen-pairs reference-targets; do
    git show "$rev:$src/results/$name.tsv" > "$out/results/$name.tsv"
done
(cd "$out" && sha256sum --strict -c "$OLDPWD/$d/inputs.sha256")
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
    -I"$out/genetik" -I"$out" "$d/probe.cpp" -o "$out/probe"
timeout 120s python3 -B "$d/audit.py" "$out" "$out/probe" "$out/output"
