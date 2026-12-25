# Reproduction commands

The historical raw run is in `results/raw/fresh-120/`; do not rerun it to inspect this report. Reproduction requires the pinned support worktrees below and a Jetson with the same toolchain for byte parity. These commands create a separate output directory and do not alter the retained run.

## Pinned source worktrees

| Variable | Required commit |
|---|---|
| `V` (nonlinear domain selection) | `99590a81a35dcda978ef552615bf811536f96e1a` |
| `G` (nonlinear gradient confirmation) | `5dee970c27ec0b82751a8c4c743ec1e52aca0c78` |
| `C` (nonlinear full-pool continuation) | `518dbb1853c9598e67c26af2b73f223f7b995955` |
| `T` (nonlinear coefficient tolerance) | `eacb10ba445b04a2463d6d200517d5722959c8cb` |
| `H` (nonlinear structure audit) | `fec7d48342e081314035a360cc64a17eaf7210b6` |
| `E` | this directory in this results branch |

Fetch each reference branch and verify its commit before using it. From `E`, run `sha256sum -c results/SHA256SUMS.txt` to verify the retained artifacts. `build_runtime.sh` checks all five pins and creates strict optimized GCC builds with `-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread`.

## Qualification and build

```bash
set -euo pipefail
E="$PWD/benchmarks/engineering/nonlinear_reserved_starts_20261225"
# Set V, G, C, T, H to the verified worktree roots above.
B="/tmp/nonlinear-reserved-runtime-new"
python3 -B "$E/audit.py" \
  "$V/benchmarks/engineering/nonlinear_domain_selection_20261225/results" \
  "$G/benchmarks/engineering/nonlinear_gradient_confirmation_20261225/results/fresh-screen-20261225.tar.gz" \
  "$B/archive-audit"
cmp "$E/results/decisions.tsv" "$B/archive-audit/decisions.tsv"
cmp "$E/results/losses.tsv" "$B/archive-audit/losses.tsv"
cmp "$E/results/summary.json" "$B/archive-audit/summary.json"
python3 -B -m unittest discover -s "$E" -p 'test_*.py' -v
"$E/build_runtime.sh" "$E" "$V" "$G" "$C" "$T" "$H" "$B"
```

To recheck same-toolchain slots, extract the pinned archive and run:

```bash
mkdir "$B/archive"
tar -xzf "$G/benchmarks/engineering/nonlinear_gradient_confirmation_20261225/results/fresh-screen-20261225.tar.gz" -C "$B/archive"
python3 -B "$E/verify_slots.py" "$B/bin/original" "$B/variants" "$B/shared" \
  "$B/archive/fresh-screen-20261225" "$B/slot-replay"
```

## Fresh schedule command

The confirmation schedule is fixed at `schedule.tsv`. The pre-run harness and settings were frozen in commit `2713cb59` before any scheduled ID was run. Use a new empty run directory if an independent replay is authorized:

```bash
RUN="$B/fresh-120"
python3 -B "$E/run_reserved.py" --binaries "$B/bin" \
  --schedule "$E/schedule.tsv" --out "$RUN"
```

Do not change the runner ceiling, schedule, seeds, fit settings, policy order, reserve trigger, decision rule or thresholds. No child is retried.

## Post-selection correction, scoring and analysis

The original runner selection file is kept unchanged. Its family label is corrected into a new file from the exact frozen schedule; the correction does not change candidate or fit fields.

```bash
python3 -B "$E/correct_family_metadata.py" \
  "$RUN/selected.tsv" "$E/schedule.tsv" "$RUN/selected-corrected.tsv"
python3 -B "$E/score_reserved.py" --selected "$RUN/selected-corrected.tsv" \
  --guard "$B/bin/guard" --domain-batch "$B/bin/domain_batch" \
  --witness "$H/benchmarks/engineering/equation_discovery_20261221/equation_witness/witness.py" \
  --out "$RUN/scoring-final"
python3 -B "$E/analyze_results.py" "$RUN" "$RUN/final-analysis"
```

Selection happens before the scorer starts and reads training MSE only. Native assessment, boundary checking, negative controls and interval witnesses cannot change selected candidates. The analysis uses exact paired sign tests with Holm correction on P–D and P–R, plus 20,000 fixed-seed dataset-level paired bootstrap replicates. The R–D calculation is supplementary and not part of that Holm family.

## Review raw evidence

- `results/raw/fresh-120/process-accounting.jsonl` has one record per child with status, process-tree CPU, parent polling CPU, elapsed time and RSS.
- `results/raw/fresh-120/runs/` has one trace per schedule ID.
- `results/raw/fresh-120/screens.tar.gz` retains all screen output files, original/full slots and shared work counters. The analysis script reads shared-work counters directly from the archive when the directory is absent; extract the archive to a scratch directory to inspect all slot rows.
- `results/raw/fresh-120/fits/` has exact optimizer start histories.
- `results/raw/fresh-120/selected.tsv` is the unchanged runner output; `selected-corrected.tsv` fixes only the schedule-derived family label.
- `scoring-corrected/` preserves the first complete native score/domain/witness run whose JSON projection omitted score columns; `scoring-final/` is the deterministic complete replay with joined score fields.
- `results/final-analysis/` has the final summaries and paired records. `results/archive-analysis-check/` is a deterministic archive-backed analysis replay check.
