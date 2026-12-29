# Adaptive nonlinear retry benchmark

[Results](REPORT.md) · [Plan](PLAN.md) · [Raw training calls](evidence/runs.jsonl.gz) · [ARM64 handoff](JETSON_TASK.md)

The [fixed source](https://github.com/karlphillip/Genetik/commit/c13f61006a3472c1c5dad62bf2366f11fc0556bb)
uses headers from [production](https://github.com/karlphillip/Genetik/commit/7f9e845780d1c9442822dccf1d1a2b0dedd38aab).
The later evidence commit adds the frozen target columns, checks and report.
All the input data for this experiment are in this Git checkout.

Use Linux, Bash, GCC and Python 3.11 or later. Run the sections below from
the repository root in an isolated worktree. Only the supplementary
algebra and score check requires SymPy. Use one shell so the paths point to
the same temporary directory throughout.

## Verify the published evidence without fitting

```bash
set -euo pipefail
d=benchmarks/engineering/adaptive_retry_20261229
b="$PWD/build/benchmarks/adaptive"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$w/replay"
for file in per_case.csv summary.json witnesses.json; do
    cmp "$d/evidence/$file" "$w/replay/$file"
done
python3 -B "$d/account.py" "$d/evidence" "$w/replay" > "$w/recount.json"
cmp "$d/evidence/recount.json" "$w/recount.json"
(cd "$d" && python3 -B -m unittest -v test_screen.Proof)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

With SymPy installed, verify the rational expansions and independently
evaluate all returned expressions on the four input splits.

```bash
python3 -B "$d/portable.py" crosscheck "$d/evidence" "$w/replay" > "$w/check.json"
```

Compare with [cross.json](evidence/cross.json). Different libm versions can
affect the last bits. Report any classification change. Keep expanded
exponential identities distinct from the restricted criterion.

## Build and rehearse

```bash
bash "$d/build.sh"
"$b/screen" contracts
dev=$(mktemp -d "$b/disposable.XXXXXXXX")
rmdir "$dev"
timeout 120 python3 -B "$d/run.py" "$b/screen" "$dev" test
(cd "$d" && DEV_OUTPUT="$dev" timeout 120 python3 -B -m unittest -v test_screen test_account)
bash "$d/checks.sh" release
bash "$d/checks.sh" sanitize
```

The smoke uses disposable ID 66105, a case with partial retry capacity
on the reference host. If this condition changes, report the discrepancy.
The Release sweep tests all 128 positive caps with three settings each
(local, objective, both). The no-budget path skips fitting and is tested
by the native routing contracts. Release also runs the multi-translation-unit
coefficient reconstruction and nonlinear pair tests. The ASan/UBSan smoke
has no leak detection and excludes the 512 MiB Release address-space
limit. Its 120-second per-child timeouts are separate from the panel.

## Live portable panel

Run these commands only for a new authorized portability replay. They
always use the published target bits. All 18 regression inputs appear
first followed by the shuffled 192 fresh cases. Do not separately fit the
incident or the archived controls before running this schedule.

```bash
(ulimit -t 800; timeout -k 3 1200 python3 -B "$d/portable.py" run "$b/screen" "$w/panel")
python3 -B "$d/portable.py" audit "$w/panel" "$w/audit"
python3 -B "$d/account.py" "$w/panel" "$w/audit" > "$w/current.json"
python3 -B "$d/compare.py" "$d/evidence" "$w/panel" > "$w/comparison.json"
python3 -B "$d/portable.py" crosscheck "$w/panel" "$w/audit" > "$w/current-cross.json"
```

The live native process sees only training rows, the policy letter and a
control draw. It never sees the expected outcomes or the stored expression.
There are 128 training rows, 256 independent interpolation rows, 256
outside-box rows and 27 boundary probes. The driver closes and hashes the
training log before the native evaluator receives any assessment data.
Every call has its own stdout and measured process cost. The single B run
per ID is included once in physical CPU and in each alternative's attributed
cost. A refusal remains in its denominator. No timed-out run is retried.

## Reading the evidence

- [controls.json](controls.json) binds the 18 regression IDs to the
  original four hashes, target, control draw and earlier B/T/F work,
  starts and outputs. The historical records are in the
  [480-case archive](https://github.com/karlphillip/Genetik/tree/d1e33642bec65f414376445204a6266e31cb161d/benchmarks/engineering/conditional_eighth_slot_20261229/evidence)
  and [the incident](https://github.com/karlphillip/Genetik/tree/8d84eabbd14755e150999ea61e5453723d6fe2f3/benchmarks/engineering/last_slot_displacement_20261229/evidence/incident).
- [Per-case CSV](evidence/per_case.csv) uses zero-based source_slot.
  The independent [recount](evidence/recount.json) uses one-based source,
  with zero for no retry. In both, a zero retry cap means no extra call.
  A partial retry means the allowance was positive but below 128,
  regardless of how many attempts were actually used.
- Each native trial contains basis ID, rank, two screening errors, spent
  attempts, pre/post-reconstruction relative residual, L2, reconstruction
  evaluations, original seed, fitted and reconstructed expressions, local
  attempt limit and fit stop. The last line names the selected index
  (zero based, −1 for refusal). The two final numeric fields are timings.
- [summary.json](evidence/summary.json) has the per-family and paired
  results. The separate recount reads the raw log and checks the full
  T prefix, budget accounting, inclusion of admitted winners, selected
  expressions, and paired counts against the case table. It also reports
  effective policy CPU, stopping reasons for partial grants and work in B.
- The x86-64 collection used `run.py BINARY OUTPUT panel` directly and
  `analyze.py OUTPUT AUDIT` on the generated rows. After scoring, the
  four target files were generated by `portable.py pack` into an absent
  directory. Each row hash was checked against the original records before
  packing. The portable audit reconstructs the same ID-seeded input
  coordinates and replaces the targets with the recorded binary64 values.

## Optional verification against previous records

With the two earlier investigations already checked out, use their
evidence directories named in the controls.json paragraph above as
`prior` (the 480-case investigation) and `parent` (the displacement
investigation). This optional check independently identifies the 17
historical cases from the original T trial rows and checks labels,
hashes, choices and outputs against the original records.

```bash
python3 -B "$d/check_controls.py" "$prior" "$parent"
```

## Exploratory opportunity replay

Run `python3 -B "$d/opportunity.py"` for this checkout alone. To
reproduce the full four-stratum file, use the previous paths above.

```bash
python3 -B "$d/opportunity.py" "$prior" "$parent" > "$w/opportunity.json"
cmp "$w/opportunity.json" "$d/evidence/opportunity.json"
```

This reorders saved decisions only, assumes a deterministic fit of an
unchanged seed, and never invokes an optimizer. The script refuses to
impute a missing retry. It excludes the 17 duplicated controls from the
combined audit and counts the incident separately. The fresh comparisons
and the post-hoc policy have different evidentiary status.
