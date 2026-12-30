#!/usr/bin/env bash
# Resolve both study snapshots from the local Git database, without switching branches.
set -euo pipefail
cd "$(dirname "$0")/../../.."
w=${1:?pass an unused output directory}
mkdir "$w"
for spec in \
  "audit 75a1887baa50634879120dc8383cfa5177c00b47 coefficient_ambiguity_20261229" \
  "confirmation 46551de34d3826f9142d9febd0e41a01f8c483fa ambiguity_confirmation_20261229"
do
    read -r panel sha name <<< "$spec"
    test "$(git rev-parse --verify "$sha^{commit}")" = "$sha"
    mkdir "$w/$panel"
    prefix="benchmarks/engineering/$name"
    git ls-tree -r --name-only -z "$sha" -- "$prefix/" |
        while IFS= read -r -d '' file; do
            dest="$w/$panel/${file#"$prefix/"}"
            mkdir -p "$(dirname "$dest")"
            git cat-file blob "$sha:$file" > "$dest"
        done
    (cd "$w/$panel" && sha256sum --strict -c SHA256SUMS)
done
