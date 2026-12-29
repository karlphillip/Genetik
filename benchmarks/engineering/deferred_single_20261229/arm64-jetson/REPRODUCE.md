# Reproduction and integrity checks

Run from the root of the pinned checkout. These commands verify the exact
inputs, raw ARM64 records and offline decisions; they do not execute any fit.

```bash
set -euo pipefail
d=benchmarks/engineering/deferred_single_20261229
r="$d/arm64-jetson"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
(cd "$r" && sha256sum --strict -c SHA256SUMS)
mkdir -p build/benchmarks/deferred
w=$(mktemp -d build/benchmarks/deferred/replay.XXXXXXXX)
python3 -B "$d/portable.py" audit "$r/evidence" "$w/audit"
cmp "$r/evidence/per_case.csv" "$w/audit/per_case.csv"
cmp "$r/evidence/summary.json" "$w/audit/summary.json"
cmp "$r/evidence/witnesses.json" "$w/audit/witnesses.json"
python3 -B "$d/decision.py" "$r/evidence" "$w/audit" > "$w/decision.json"
cmp "$r/evidence/current.json" "$w/decision.json"
python3 -B "$d/slack.py" "$r/evidence" "$w/audit" > "$w/slack.json"
cmp "$r/evidence/current-slack.json" "$w/slack.json"
python3 -B "$d/compare.py" "$d/evidence" "$r/evidence" > "$w/comparison.json"
cmp "$r/evidence/comparison.json" "$w/comparison.json"
python3 -B "$d/portable.py" crosscheck "$r/evidence" "$w/audit" > "$w/cross.json"
cmp "$r/evidence/current-cross.json" "$w/cross.json"
python3 -B "$r/crossarch_summary.py" "$d/evidence" "$r/evidence" > "$w/crossarch-summary.json"
cmp "$r/evidence/crossarch-summary.json" "$w/crossarch-summary.json"
```

The retrospective opportunity count was also reproduced from the two
published predecessors without fitting:

```bash
d=benchmarks/engineering/adaptive_retry_20261229
prior=/path/to/Genetik-conditional-eighth-slot-20261229/benchmarks/engineering/conditional_eighth_slot_20261229/evidence
translation=/path/to/Genetik-last-slot-displacement-20261229/benchmarks/engineering/last_slot_displacement_20261229/evidence
python3 -B "$d/opportunity.py" "$prior" "$translation" > "$w/opportunity.json"
cmp "$d/evidence/opportunity.json" "$w/opportunity.json"
```

The original fixed 237-case panel has already been consumed once for this
portability qualification. Its raw `runs.jsonl.gz`, score records, hashes and
audit results are retained under `evidence/`. Do not launch the same schedule
again as a reproduction or replace any case. For provenance, the command used
for that one run was:

```bash
(ulimit -t 800; timeout -k 3 1200 python3 -B "$d/portable.py" run \
  build/benchmarks/deferred/screen "$w/panel")
```

It used the fixed `selection.json`, released target columns and frozen runner
limits from the source branch. This is not a command to repeat the run.

The strict Release build and disposable checks were run before the panel:

```bash
bash "$d/build.sh"
build/benchmarks/deferred/screen contracts
timeout 180 python3 -B "$d/run.py" build/benchmarks/deferred/screen "$w/disposable" test
(cd "$d" && DEV_OUTPUT="$w/disposable" timeout 180 python3 -B -m unittest -v test_screen test_decision)
bash "$d/checks.sh" release
bash "$d/checks.sh" sanitize
```

The full outputs and measured resource record from the one-shot panel are in
`evidence/`; build and engineering checks are not part of the panel CPU
charge.
