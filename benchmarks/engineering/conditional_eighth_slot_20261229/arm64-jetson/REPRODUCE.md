# Reproduce the ARM64 portability evidence

From the repository root at this branch, with GCC, Python 3.11+, and the
published frozen source/input files:

```bash
set -euo pipefail
d=benchmarks/engineering/conditional_eighth_slot_20261229
b="$PWD/build/benchmarks/slot"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$b/archive-replay"
for f in per_case.csv summary.json witnesses.json; do cmp "$d/evidence/$f" "$b/archive-replay/$f"; done
python3 -B "$d/diagnose.py" "$d/evidence" "$b/archive-replay" > "$b/archive-diag.json"
cmp "$b/archive-diag.json" "$d/evidence/diag.json"
bash "$d/build.sh"
"$b/screen" contracts
python3 -B "$d/run.py" "$b/screen" "$b/disposable" test
(cd "$d" && DEV_OUTPUT="$b/disposable" python3 -B -m unittest -v test_screen)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

To reproduce the already-collected fixed panel once on ARM64, do not overwrite
the published evidence. Use a new empty output directory:

```bash
rep="$b/new-arm64-replay"
mkdir -p "$rep"
(ulimit -t 800; timeout -k 3 1200 python3 -B "$d/portable.py" run "$b/screen" "$rep/panel")
timeout 240 python3 -B "$d/portable.py" audit "$rep/panel" "$rep/audit"
python3 -B "$d/diagnose.py" "$rep/panel" "$rep/audit" > "$rep/diag.json"
python3 -B "$d/compare.py" "$d/evidence" "$rep/panel" > "$rep/comparison.json"
python3 -B "$d/portable.py" crosscheck "$rep/panel" "$rep/audit"
```

The submitted raw panel, audit, diagnostic, comparison, and cross-check are
under `arm64-jetson/`. The `any_non_timing_field` comparison flag is broad;
inspect stable signatures and score records separately as described in
`REPORT.md`.
