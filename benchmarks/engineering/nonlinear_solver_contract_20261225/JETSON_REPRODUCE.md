# Reproduction commands

These commands were run on the Jetson against the pinned source and reference worktrees. They do not use assessment labels during any fit. `OUT` must be a new scratch directory.

```bash
SOURCE=/path/to/solver-contract-worktree
REFERENCE=/path/to/cascade-reference-worktree
RESULTS=/path/to/results-worktree
OUT=/path/to/scratch
export OUT
mkdir -p "$OUT"
D="$SOURCE/benchmarks/engineering/nonlinear_solver_contract_20261225"
P="$REFERENCE/benchmarks/engineering/nonlinear_cascade_20261225/results/jetson-20261225/fresh"

(cd "$D" && sha256sum --strict -c SHA256SUMS)
(cd "$P" && sha256sum --strict -c "$D/ARCHIVE.sha256")
bash "$D/build.sh" "$SOURCE" "$OUT/api"
bash "$REFERENCE/benchmarks/engineering/nonlinear_cascade_20261225/implementation/build.sh" "$REFERENCE" "$OUT/reference"
python3 -B "$D/audit.py" "$P" "$OUT/api/fixtures" > "$OUT/audit.json"
python3 -B "$D/replay.py" fit "$P" "$OUT/api" "$OUT/replay"
python3 -B "$D/replay.py" score "$P" "$OUT/api" "$OUT/replay" > "$OUT/replay-summary.json"
python3 -B "$D/qualify.py" smoke "$OUT/api" "$OUT/reference/expanded"
python3 -B "$D/qualify.py" fit "$OUT/api" "$OUT/reference/expanded" "$OUT/fresh"
python3 -B "$D/qualify.py" score "$OUT/api" "$OUT/reference/expanded" "$OUT/fresh"
python3 -B "$RESULTS/benchmarks/engineering/nonlinear_solver_contract_20261225/analysis.py"
```

The fresh fit command runs the frozen 144-dataset/288-call schedule once. Do not rerun it when regenerating summaries. The generated `runs.jsonl` and `scores.jsonl` are retained in `results/jetson-20261225/fresh/` with their original per-run CPU, input/output hashes, outputs, independent scores and witnesses.

A separate maximum-shape RSS sample can be reproduced without `/usr/bin/time` using:

```bash
"$OUT/api/fixtures" train 82160047 > "$OUT/max-shape-input.tsv"
python3 - <<'PY'
import resource, subprocess
p = subprocess.run([str(__import__('pathlib').Path(__import__('os').environ['OUT']) / 'api/probe')],
                    input=open(str(__import__('pathlib').Path(__import__('os').environ['OUT']) / 'max-shape-input.tsv'),'rb').read(),
                    stdout=subprocess.DEVNULL, check=True)
print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, 'KiB')
PY
```
