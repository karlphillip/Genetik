# Reproduction commands

Run from a clean full checkout of the published investigation commit on the
Jetson. Commands use only unprivileged local tools. Do not mix regenerated
labels with another schedule.

```bash
set -euo pipefail
d=benchmarks/engineering/structural_composition_20261229
b="$PWD/build/benchmarks/composition"
mkdir -p "$b"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$b/offline-audit"
for f in per_case.csv summary.json witnesses.json; do
  cmp "$d/evidence/$f" "$b/offline-audit/$f"
done
python3 -B "$d/diagnose.py" "$d/evidence" > "$b/offline-diag.json"
cmp "$d/evidence/diag.json" "$b/offline-diag.json"
(cd "$d" && python3 -B -m unittest -v test_screen.Proof)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness &&
  python3 -B -m unittest -v test_witness)
bash "$d/build.sh"
preflight=$(mktemp -d "$b/preflight.XXXXXXXX")
rmdir "$preflight"
timeout 115 python3 -B "$d/run.py" "$b/screen" "$preflight" test
(cd "$d" && DEV_OUTPUT="$preflight" timeout 60 python3 -B -m unittest -v test_screen)

# One fixed panel run. Do not rerun failed IDs; preserve incomplete output.
rep=$(mktemp -d "$b/host.XXXXXXXX")
(ulimit -t 420; timeout 720 python3 -B "$d/portable.py" run "$b/screen" "$rep/panel")
python3 -B "$d/portable.py" audit "$rep/panel" "$rep/audit"
python3 -B "$d/diagnose.py" "$rep/panel" > "$rep/diagnosis.json"
python3 -B "$d/compare.py" "$d/evidence" "$rep/panel" > "$rep/comparison.json"
python3 -B "$d/portable.py" crosscheck "$rep/panel" "$rep/audit" > "$rep/crosscheck.json"
```

The qualification output in `raw/` is the sanitized completed run from this
Jetson. `meta.json` records its architecture, compiler, flags, source digests,
binary digest and total resource use. The three gzip files preserve the raw
panel records; the audit files preserve recomputed per-case results, summary,
and interval witnesses.
