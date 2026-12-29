# Conditional full ninth start

[Fixed plan](PLAN.md) · [Results](REPORT.md) · [ARM64 replay task](JETSON_TASK.md) · [Case table](evidence/per_case.csv)

The [frozen source](https://github.com/karlphillip/Genetik/commit/bdb6b9bbff73a5045335d53aa5bb522c5649a7d6)
is based on [production](https://github.com/karlphillip/Genetik/commit/7f9e845780d1c9442822dccf1d1a2b0dedd38aab).
Its evidence commit adds the retained outputs, portable input columns,
secondary decision checks and report. This comparison uses ordinary
unprivileged Linux commands on public APIs and synthetic inputs. It does
not change any library or campaign configuration.

Use a fresh isolated checkout at the evidence commit. Run each block in
the same Bash session from the checkout root. The reference build uses
GCC with strict FP, Python 3.12 and SymPy 1.14. Only crosscheck.py needs
SymPy. All inputs for the portable replay are in this checkout.

## Offline verification

```bash
set -euo pipefail
d=benchmarks/engineering/full_ninth_20261229
b="$PWD/build/benchmarks/ninth"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
timeout 240 python3 -B "$d/portable.py" audit "$d/evidence" "$w/replay"
for file in per_case.csv summary.json witnesses.json; do
    cmp "$d/evidence/$file" "$w/replay/$file"
done
timeout 120 python3 -B "$d/decision.py" "$d/evidence" "$w/replay" > "$w/recount.json"
cmp "$d/evidence/decision.json" "$w/recount.json"
python3 -B "$d/diagnostics.py" "$d/evidence" "$w/replay" > "$w/diagnostics.json"
cmp "$d/evidence/diagnostics.json" "$w/diagnostics.json"
timeout 240 python3 -B "$d/portable.py" crosscheck "$d/evidence" "$w/replay" > "$w/cross.json"
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

Compare [cross.json](evidence/cross.json) with the local output. Report
any classification change independently of last-bit score differences.
The supplementary SymPy check uses binary64 literals interpreted as
exact rational numbers. Its secondary expansion allows more exponential
identities than the primary criterion. The separate interval checker
can disprove equality. Its unresolved status alone establishes nothing.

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

The 18 cases here are disposable. The smoke tests a partial J allowance
on 72005 and a full allowance for N and R. It checks that identical
control draws lead to identical ninth fits. The Release cap sweep uses
all 128 positive attempt limits in three configurations. The two
multi-translation-unit API contracts run independently. The disposable
ASan/UBSan smoke disables leak detection, has no Release address space
limit and allows 300 seconds per child.

## Live portable panel

Run only as a separate portability check. Do not separately fit the
historical controls. The portable runner regenerates input coordinates
with the same seeds and uses the stored response bits. It collects
all training records and closes the log before any assessment pass.

```bash
(ulimit -t 800; timeout -k 3 1200 python3 -B "$d/portable.py" run "$b/screen" "$w/panel")
timeout 240 python3 -B "$d/portable.py" audit "$w/panel" "$w/audit"
timeout 120 python3 -B "$d/decision.py" "$w/panel" "$w/audit" > "$w/current.json"
python3 -B "$d/diagnostics.py" "$w/panel" "$w/audit" > "$w/current-diagnostics.json"
timeout 120 python3 -B "$d/compare.py" "$d/evidence" "$w/panel" > "$w/comparison.json"
timeout 240 python3 -B "$d/portable.py" crosscheck "$w/panel" "$w/audit" > "$w/current-cross.json"
```

The schedule is 241 historical cases, then 256 shuffled new datasets.
B and N run on the 237 deferred-single cases. The four additional
legacy cases and the fresh panel run B then T/J/N/R in randomized order
when B returns residual refusal. The case input has three coordinates
and one target per row. The fit process receives only the training rows,
arm and a fixed control draw. Each extended arm screens and fits its
own starts. Shared B CPU is counted once physically and included in
each policy cost. The LM cap bounds loss attempts in the extension.
It does not include screening, baseline calls or reconstruction work.
Report the actual maximum alongside aggregate totals.

## Optional comparison with prior checkouts

Use the directories containing the two earlier x86-64 checkouts for
`previous_checkout` and `adaptive_checkout`. The two commits are
[deferred single](https://github.com/karlphillip/Genetik/commit/879c9c8c1c41130f65a3a7d37700a78bd8cc8347)
and [adaptive retry](https://github.com/karlphillip/Genetik/commit/b585ab11bd5b7ddaf69d5fae1f03c6737bf89760).

```bash
old="$previous_checkout/benchmarks/engineering/deferred_single_20261229/evidence"
prior="$adaptive_checkout/benchmarks/engineering/adaptive_retry_20261229/evidence"
python3 -B "$d/historical.py" "$old" "$prior" | cmp - "$d/controls.json"
python3 -B "$d/match.py" "$d/evidence" "$old" "$prior" > "$w/match.json"
cmp "$d/evidence/match.json" "$w/match.json"
```

The historical extractor predicts N's final record by using T whenever
it admits or has no eligible retry. Otherwise it appends the first
stalled-pair trial already performed by D or F. The comparison checks the
actual live starts against the corresponding old rows. These earlier
outputs never enter native selection. Work and decisions are compared
separately so one changed diagnostic does not hide a changed model.

## Records

- [Training calls](evidence/runs.jsonl.gz) store candidate pools and
  trial rows. Trial fields are the tag, library index, affine rank,
  affine error, tangent error, loss attempts, relative residual before
  and after reconstruction, selected L2, reconstruction evaluations,
  seed, fit, reconstructed expression, local cap and stopping reason.
  The final row records visited, singular, attempts, zero-based winner
  or -1, expression and two internal times.
- [Scores](evidence/scores.jsonl.gz) bind expressions and split hashes to
  the four MSEs. [Summary](evidence/summary.json) gives family-level
  measures. [Decision checks](evidence/decision.json) include retry
  sources, caps and spend, original headroom, overages relative to
  1,024, discordant IDs and the gate outcomes. A loss attempt above
  1,024 in N or R is explicitly within the policy if at most 1,152.
- The x86-64 collection used run.py with the same arguments as the live
  portable block, omitting the mode word run. After training and scoring,
  analyze.py and crosscheck.py ran on the generated rows. The
  `portable.py pack` command checked the four split hashes and saved
  the response columns in evidence/targets as little-endian binary64.
  For portable checks always use portable.py, which loads those bits.
