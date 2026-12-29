# ARM64 portability reproduction

Run from the root of commit `06671e147434df313090b728a78a3ddd53d51ebf`
on the ARM64 Jetson. The checked-in `runs.jsonl.gz`, `scores.jsonl.gz`,
`library.tsv.gz`, and `meta.json` are the single authorized fixed-panel run.
Do not rerun it to recreate the published result.

The environment used GCC 13.3.0, Python 3.12.3, and
`aarch64` Ubuntu 24.04. Build and verify the source/archive first:

```bash
set -euo pipefail
d=benchmarks/engineering/structural_confirmation_20261229
b="$PWD/build/benchmarks/composition"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
bash "$d/build.sh"
```

The build uses `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math
-pthread -Wall -Wextra -Wpedantic -Werror`.

Offline audit of the published x86-64 records (no fits):

```bash
work=$(mktemp -d "$b/offline-audit.XXXXXXXX")
python3 -B "$d/portable.py" audit "$d/evidence" "$work/replay"
for file in per_case.csv summary.json witnesses.json; do
  cmp "$d/evidence/$file" "$work/replay/$file"
done
python3 -B "$d/diagnose.py" "$d/evidence" "$work/replay" > "$work/diag.json"
cmp "$d/evidence/diag.json" "$work/diag.json"
python3 -B "$d/last_slot.py" "$d/evidence" > "$work/last_slot.json"
cmp "$d/evidence/last_slot.json" "$work/last_slot.json"
(cd "$d" && python3 -B -m unittest -v test_screen.Proof)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

To rehearse the public runner on disposable development IDs and execute all
screen tests, create a fresh output directory (the runner requires it not to
exist) and pass it to the suite:

```bash
testout=$(mktemp -d "$b/preflight.XXXXXXXX")
rmdir "$testout"
timeout 115 python3 -B "$d/run.py" "$b/screen" "$testout" test
(cd "$d" && DEV_OUTPUT="$testout" timeout 60 python3 -B -m unittest -v test_screen)
```

The completed ARM64 panel is under `arm64-jetson/`. Rebuild its portable
analysis without rerunning policy searches:

```bash
mkdir -p "$b/arm64-replay"
python3 -B "$d/portable.py" audit "$d/arm64-jetson" "$b/arm64-replay/audit"
python3 -B "$d/diagnose.py" "$d/arm64-jetson" "$b/arm64-replay/audit" \
  > "$b/arm64-replay/diag.json"
python3 -B "$d/compare.py" "$d/evidence" "$d/arm64-jetson" \
  > "$b/arm64-replay/comparison.json"
python3 -B "$d/last_slot.py" "$d/arm64-jetson" \
  > "$b/arm64-replay/last_slot.json"
python3 -B "$d/portable.py" crosscheck "$d/evidence" "$b/arm64-replay/audit" \
  > "$b/arm64-replay/cross.json"
```

The cross-check is optional and requires SymPy. The recorded ARM64 run used
SymPy 1.12; the x86-64 archive used SymPy 1.14. Both produced the same
restricted and expanded proof sets and score values.

The runner is intentionally bounded in `run.py`: each child gets 3 CPU
seconds, 10 elapsed seconds, and a 512 MiB `RLIMIT_AS`; each alternative plus
its shared B result is checked against 6 process-CPU seconds. The external
panel invocation also used `ulimit -t 600` and `timeout -k 3 960`. The fixed
panel schedule is run once only; failures are not to be retried.
