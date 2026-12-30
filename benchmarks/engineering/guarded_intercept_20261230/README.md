# Guarded-upstream profiled-intercept experiment

This is a benchmark-only comparison of the archived N policy and a deterministic experimental policy P. It changes no production header, default or public API. The frozen population is the 241 historical `ninth` cases matched by case ID and training-row SHA across the pinned N archive and coefficient-ambiguity audit. It includes 192 ordinary, 32 stress, 13 regression and four legacy cases. The later 256-case confirmation panel is not used.

## Reproduction

From a checkout with the pinned commits listed in `inputs.json` available locally:

```bash
set -euo pipefail
d=benchmarks/engineering/guarded_intercept_20261230
python3 -B "$d/verify_sources.py"
python3 -B "$d/attribute.py" /tmp/guarded-intercept-attribution
cmp /tmp/guarded-intercept-attribution/summary.json \
  <(git show 51d63717bf90852e37ee81333d1177252eb7b746:benchmarks/engineering/guarded_upstream_attribution_20261230/summary.json)
cmp /tmp/guarded-intercept-attribution/refusals.csv \
  <(git show 51d63717bf90852e37ee81333d1177252eb7b746:benchmarks/engineering/guarded_upstream_attribution_20261230/refusals.csv)
bash "$d/checks.sh"
python3 -B "$d/prepare.py"
python3 -B "$d/load_training.py" /tmp/guarded-intercept-training
mkdir -p build/benchmarks/guarded_intercept
python3 -B "$d/train.py" \
  build/benchmarks/guarded_intercept/screen_n \
  build/benchmarks/guarded_intercept/screen_p \
  /tmp/guarded-intercept-training \
  /tmp/guarded-intercept-training-runs.jsonl
python3 -B "$d/score.py" \
  /tmp/guarded-intercept-training-runs.jsonl \
  build/benchmarks/guarded_intercept/screen_n \
  /tmp/guarded-intercept-scores.jsonl
python3 -B "$d/analyze_results.py" \
  /tmp/guarded-intercept-training-runs.jsonl \
  /tmp/guarded-intercept-scores.jsonl \
  /tmp/guarded-intercept-analysis
```

`prepare.py` recreates the immutable schedule and verifies its archived training bytes. `load_training.py` materializes the 128-row training inputs in a disposable directory. The native worker receives only one such training input, its archived random seed and a policy selector; it has no target text, split labels or assessment data. The separate scorer runs only after the fit outputs have closed and never chooses a candidate. The analyzer checks training-only selection, compares split scores, runs the pinned restricted identity checker and records interval-counterexample dispositions.

Use a new empty output directory for each command that uses create-only output. Do not retry scheduled fits. The worker caps are 3 process-CPU seconds, 10 elapsed seconds and 512 MiB address space. The complete scheduled fit runner stops with a partial artifact at 580 process-CPU or 880 elapsed seconds, below the 600/900 outer qualification ceiling. The per-fit allowance is at most 128 LM objective/loss attempts; each policy has a 1,152 attempt cap including its conditional ninth start. The nine-start allowance is not increased for P.

The experiment is retrospective engineering evidence on previously examined synthetic cases. Target equations and target offsets are read only by fixture generation, post-fit scoring and offline identity analysis; they are not supplied to the training executable. Mathematical identity, binary64 scoring and numerical threshold hits are reported as distinct outcomes. An interval checker that finds no counterexample is reported unresolved, not as a proof.

## Files

- `PLAN.md`: frozen comparison and decision criteria.
- `schedule.json`: immutable case IDs, training digests and seeds.
- `inputs.json`: pinned source revisions and source hashes.
- `baseline_screen.cpp`: original N implementation used in both arms.
- `screen.cpp`: N/P benchmark executable and deterministic contracts.
- `attribute.py`, `algebra.py`, `witness.py`, `fixtures.py`: offline attribution, restricted proof, witness and dataset helpers.
- `train.py`, `score.py`, `analyze_results.py`: separated training, assessment and analysis stages.
- `controls.json`: the public synthetic input metadata used to reproduce the historical rows and preserve named regression controls.

Build outputs and training rows belong in ignored `build/` or temporary directories and are excluded from the published evidence.
