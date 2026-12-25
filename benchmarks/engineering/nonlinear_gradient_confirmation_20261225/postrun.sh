#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 4 ]]; then echo "usage: $0 <results> <build-dir> <schedule.tsv> <tolerance-dir>" >&2; exit 2; fi
d=$(cd "$(dirname "$0")" && pwd)
out=$(realpath "$1"); bin=$(realpath "$2"); schedule=$(realpath "$3"); tol=$(realpath "$4")
python3 -B "$d/postprocess.py" "$out" "$schedule" --reuse-if-identical
"$bin/base" --score < "$out/native-score-input.tsv" > "$out/native-scores.tsv"
"$bin/domain_batch" < "$out/domain-input.tsv" > "$out/domain-check.tsv"
python3 -B "$tol/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225/witness.py" \
  < "$out/witness-inputs.jsonl" > "$out/witnesses.jsonl"
python3 -B "$d/analyze.py" "$out" \
  --schedule "$schedule" \
  --diagnose "$tol/benchmarks/engineering/nonlinear_coefficient_tolerance_20261225/diagnose.py"
