# Reproduce the deferred single-term benchmark

[Plan](PLAN.md) · [Results](REPORT.md) · [Jetson handoff](JETSON_TASK.md) · [All case records](evidence/per_case.csv)

The [frozen implementation](https://github.com/karlphillip/Genetik/commit/8c6b6c268209c7a39d07c7434b83a9805da4c60c)
contains the policy, analysis, fit driver, controls and rank selection
generator. Its parent is [production](https://github.com/karlphillip/Genetik/commit/7f9e845780d1c9442822dccf1d1a2b0dedd38aab).
The next commit adds the rank list, records, supplementary checks and report.
Use a fresh isolated Linux checkout with GCC, Bash and Python 3.11 or
newer. Run all blocks in the same shell from the checkout root. The
supplementary algebra and scoring pass uses SymPy.

## Check the archive without fitting

```bash
set -euo pipefail
d=benchmarks/engineering/deferred_single_20261229
b="$PWD/build/benchmarks/deferred"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$w/replay"
for file in per_case.csv summary.json witnesses.json; do
    cmp "$d/evidence/$file" "$w/replay/$file"
done
python3 -B "$d/decision.py" "$d/evidence" "$w/replay" > "$w/recount.json"
cmp "$d/evidence/recount.json" "$w/recount.json"
python3 -B "$d/slack.py" "$d/evidence" "$w/replay" > "$w/slack.json"
cmp "$d/evidence/slack.json" "$w/slack.json"
python3 -B "$d/portable.py" crosscheck "$d/evidence" "$w/replay" > "$w/cross.json"
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

Compare [cross.json](evidence/cross.json) with the local output. Report
any classification differences. Small numeric changes are possible on
a different math library. Expanded exponential proofs are supplementary.

For the optional historical provenance check, use a checkout at
[the preceding screen](https://github.com/karlphillip/Genetik/commit/b585ab11bd5b7ddaf69d5fae1f03c6737bf89760).
Run `python3 -B "$d/check_controls.py" "$previous_checkout/benchmarks/engineering/adaptive_retry_20261229/evidence"`.
This independently recovers the 12 F-only proofs versus J and verifies
the bindings and prior work records of all 13 controls.

## Build and rehearse

```bash
bash "$d/build.sh"
"$b/screen" contracts
dev=$(mktemp -d "$b/disposable.XXXXXXXX")
rmdir "$dev"
timeout 180 python3 -B "$d/run.py" "$b/screen" "$dev" test
(cd "$d" && DEV_OUTPUT="$dev" timeout 180 python3 -B -m unittest -v test_screen test_decision)
bash "$d/checks.sh" release
bash "$d/checks.sh" sanitize
```

The test panel is disposable. The smoke uses ID 72005 with a three-attempt
partial retry on x86-64. Report if the partial-start condition changes.
The Release sweep tests every positive attempt cap up to 128 in the
local fit configuration, the enclosing objective and both. It builds
multi-translation-unit coefficient reconstruction and nonlinear pair
contracts. The ASan/UBSan smoke disables leak detection, has no Release
address-space cap and allows 300 seconds per disposable child.

## Portable panel

Only for a separate, authorized portability run. Use the existing
selection.json and binary64 target files. Do not select new IDs or
fit any of the controls separately. The fixed schedule has 32 stress
cases, 13 regressions and 192 new unfiltered datasets in that order.

```bash
(ulimit -t 800; timeout -k 3 1200 python3 -B "$d/portable.py" run "$b/screen" "$w/panel")
python3 -B "$d/portable.py" audit "$w/panel" "$w/audit"
python3 -B "$d/decision.py" "$w/panel" "$w/audit" > "$w/current.json"
python3 -B "$d/slack.py" "$w/panel" "$w/audit" > "$w/current-slack.json"
python3 -B "$d/compare.py" "$d/evidence" "$w/panel" > "$w/comparison.json"
python3 -B "$d/portable.py" crosscheck "$w/panel" "$w/audit" > "$w/current-cross.json"
```

The solver receives three input coordinates and the training response
for each of 128 rows, a policy letter and a control draw. Each policy
recomputes its own shortlist. The driver completes the training log
before scoring. Each return is independently evaluated on training, 256
interpolation rows, 256 rows outside the training box and 27 boundary
probes. One shared B run is charged once physically and included in each
relevant alternative's reported CPU. Releases use a per-child address
space limit. RSS is the largest child peak. Wall and aggregate process
time are checked separately by the runner.

## Original x86-64 procedure and formats

- The original rank-only invocation ran
  `python3 -B qualify.py BINARY selection.json` in the frozen source
  directory before the measured fit panel. It used the shape of the
  generating law to enrich a diagnostic set. The eight returned indices
  and training hash of every examined ID are in [selection.json](selection.json).
  This file is fixed for replays. The shape rule is checked for every
  entry and the selected training hashes and routed T rankings are verified.
- Collection ran `python3 -B run.py BINARY OUTPUT panel` in that directory
  with the limits above. Offline analysis used `analyze.py OUTPUT AUDIT`,
  `decision.py OUTPUT AUDIT` and `crosscheck.py OUTPUT AUDIT`. After copying
  the resulting records to evidence, `portable.py pack evidence/targets`
  checked all four split hashes and saved the response columns. Coordinates
  are regenerated from the original Python seeds.
- [Raw trials](evidence/runs.jsonl.gz) store start index, affine rank,
  affine and tangent scores, actual loss attempts, relative residuals
  before and after reconstruction, selected L2, reconstruction evaluations,
  seed, fitted and reconstructed expressions, attempt cap and fit stop.
  The final line's selected index is the physical zero-based fit order,
  with -1 for no selection. The last two fields are timings.
- [Scores](evidence/scores.jsonl.gz) bind each selected expression to four
  split hashes and scores. [Summary](evidence/summary.json) groups results
  and calculates the paired ID lists. [Decision](evidence/recount.json)
  checks the order, work, admissions and safety criteria from those logs
  and the per-case rows, with exact paired tests and events by ID.
  The [witnesses](evidence/witnesses.json) give the interval check for each
  physical return. Inherited B decisions count in every policy's totals.
