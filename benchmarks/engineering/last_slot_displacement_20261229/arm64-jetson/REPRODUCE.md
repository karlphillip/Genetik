# Reproduction commands (ARM64)

Run from the repository root at the pinned investigation revision. Outputs are disposable and must not overwrite the published x86-64 evidence.

## Verify source and archived evidence

```bash
set -euo pipefail
d=benchmarks/engineering/last_slot_displacement_20261229
b="$PWD/build/benchmarks/stress"
mkdir -p "$b"
w=$(mktemp -d "$b/last-slot-verify.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$w/replay"
for f in per_case.csv summary.json witnesses.json; do cmp "$d/evidence/$f" "$w/replay/$f"; done
python3 -B "$d/displacement.py" "$d/evidence" "$w/replay" > "$w/loss.json"
cmp "$w/loss.json" "$d/evidence/displacement.json"
python3 -B "$d/guard.py" "$d/evidence" "$w/replay" > "$w/guard.json"
cmp "$w/guard.json" "$d/evidence/guard.json"
python3 -B "$d/counterexample.py" audit "$d/evidence/incident" > "$w/incident-audit.json"
cmp "$w/incident-audit.json" "$d/evidence/incident/audit.json"
(cd "$d" && python3 -B -m unittest -v test_screen.Proof)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
python3 -B "$d/portable.py" crosscheck "$d/evidence" "$w/replay" > "$w/cross.json"
```

The archived crosscheck differs in the SymPy version field only. Score, restricted identity, supplementary exponential expansion, and maximum score difference match.

## Release build, contracts and disposable rehearsal

```bash
bash "$d/build.sh"
"$b/screen" contracts
dev=$(mktemp -d "$b/disposable.XXXXXXXX")
rmdir "$dev"
python3 -B "$d/run.py" "$b/screen" "$dev" test
(cd "$d" && DEV_OUTPUT="$dev" python3 -B -m unittest -v test_screen)
```

The focused sanitizer smoke and multi-TU Release contracts are documented verbatim in `../README.md`. In the ARM64 run, ASan/UBSan completed its T, G, and F smoke stages without diagnostics, and the coefficient reconstruction and nonlinear pair multi-translation-unit executables passed.

## Incident then fixed portable panel

```bash
incident=$(mktemp -d "$b/incident.XXXXXXXX")
rmdir "$incident"
timeout -k 3 90 python3 -B "$d/reproducer.py" "$b/screen" "$incident"

panel=$(mktemp -d "$b/panel.XXXXXXXX")
rmdir "$panel"
(ulimit -t 400; timeout -k 3 650 python3 -B "$d/portable.py" run "$b/screen" "$panel")
python3 -B "$d/portable.py" audit "$panel" "$panel/audit"
python3 -B "$d/guard.py" "$panel" "$panel/audit" > "$panel/guard.json"
python3 -B "$d/displacement.py" "$panel" "$panel/audit" > "$panel/displacement.json"
python3 -B "$d/compare.py" "$d/evidence" "$panel" > "$panel/compare.json"
python3 -B "$d/portable.py" crosscheck "$panel" "$panel/audit" > "$panel/cross.json"
python3 -B "$d/equivalent_starts.py" "$panel" "$panel/cross.json" > "$panel/equivalent.json"
```

The fixed portable mode consumes the included selection and binary64 target files. Do not invoke rank selection, regenerate cases, or replace a case after inspecting its outcome. Per-child limits are 3 CPU seconds, 10 elapsed seconds and 512 MiB address space; B plus one extension must fit 6 CPU seconds. The live panel used the outer 400 CPU / 650 elapsed limits.

## Published output map

- `evidence/runs.jsonl.gz`, `scores.jsonl.gz`, `library.tsv.gz`, `meta.json`: raw live panel.
- `evidence/per_case.csv`, `summary.json`, `witnesses.json`: independent audit output.
- `guard.json`, `displacement.json`, `compare.json`, `cross.json`, `equivalent.json`: exact audits against frozen policy and x86-64 evidence.
- `incident/result.json`, `trials.jsonl`: live incident output; `frozen-audit.json`: offline replay of the supplied incident archive.
- `SHA256SUMS`: checksums of this ARM64 evidence directory.
