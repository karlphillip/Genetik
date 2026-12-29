# Reproduce the structural ranking and intercept comparison

[Report](REPORT.md) · [Plan committed before the panel](PLAN.md) · [Results](evidence/summary.json) · [ARM64 handoff](JETSON_TASK.md)

This directory is an isolated feasibility benchmark. It uses public C++20
APIs and a training-only prototype. There are no changes to the library,
build system, installed headers, evolutionary search or defaults.
Use a Git checkout with the parent commit available. The archive's metadata
pins the original analyzer. The corrected seed checker verifies the original
source using `git show` and the correction is in the manifest. No manual downloads,
service, elevated privileges or separate data repository are needed.

## Verify the published result without running any fits

From the repository root in Bash on Linux, use Python 3.11 or later.
The main analysis and interval checks use only the standard library.
The optional cross-check was run with SymPy 1.14.0.

```bash
set -euo pipefail
d=benchmarks/engineering/structural_confirmation_20261229
b="$PWD/build/benchmarks/composition"
mkdir -p "$b"
work=$(mktemp -d "$b/audit.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$work/replay"
for file in per_case.csv summary.json witnesses.json; do
    cmp "$d/evidence/$file" "$work/replay/$file"
done
python3 -B "$d/diagnose.py" "$d/evidence" "$work/replay" > "$work/diagnosis.json"
cmp "$d/evidence/diag.json" "$work/diagnosis.json"
python3 -B "$d/last_slot.py" "$d/evidence" > "$work/last_slot.json"
cmp "$d/evidence/last_slot.json" "$work/last_slot.json"
(cd "$d" && python3 -B -m unittest -v test_screen.Proof)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

With SymPy available, also run

```bash
python3 -B "$d/portable.py" crosscheck "$d/evidence" "$work/replay"
```

The cross-check repeats the selected-expression algebra with exact rationals,
first preserving exponentials as atomic functions, then expanding them. It
scores the returned expressions using Python arithmetic on the reconstructed
rows. Inspect [the supplementary result](evidence/cross.json).
The broader check allows exponential expansion and remains secondary.
Only the restricted rules in the fixed plan count for the primary tests.

## Build and rehearse

Use the variables defined above. The original host used GCC 14.2 and
Python 3.12.16. Build flags are in [build.sh](build.sh) and the captured
[metadata](evidence/meta.json). Use a new worktree or an unused build
directory for each incompatible toolchain.

```bash
bash "$d/build.sh"
testout=$(mktemp -d "$b/preflight.XXXXXXXX")
rmdir "$testout"
timeout 115 python3 -B "$d/run.py" "$b/screen" "$testout" test
(cd "$d" && DEV_OUTPUT="$testout" timeout 60 python3 -B -m unittest -v test_screen)
```

Only the thirteen disposable development IDs are used here. The eleven tests check
restricted identities, incorrect neighboring literals, counterexamples,
statistics, input separation, binding, rejected tampering, deterministic
replay, intercept removal and rejection of extra input data.

To run focused multi-translation-unit API contracts separately, execute
from the repository root with the same variables.

```bash
features=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik)
for suite in coefficient_reconstruction nonlinear_pair; do
    src="$suite"
    if [ "$suite" = nonlinear_pair ]; then src=nonlinear_pair_regression; fi
    timeout 240 g++ "${features[@]}" "tests/$src.cpp" "tests/${suite}_peer.cpp" -o "$b/$suite"
    timeout 100 "$b/$suite"
done
```

## Replicate the fixed 272-case panel on another host

Do this once per authorized replication. Keep the published outputs intact.
The panel command uses the published binary64 target values to isolate
host-library differences in input generation. Only training data enters
the fit executable. Read the resulting report before interpreting differences.
A repeat of these IDs measures portability, never independent replication
on fresh datasets.

```bash
rep=$(mktemp -d "$b/host.XXXXXXXX")
(ulimit -t 600; timeout -k 3 960 python3 -B "$d/portable.py" run "$b/screen" "$rep/panel")
python3 -B "$d/portable.py" audit "$rep/panel" "$rep/audit"
python3 -B "$d/diagnose.py" "$rep/panel" "$rep/audit" >"$rep/diagnosis.json"
python3 -B "$d/compare.py" "$d/evidence" "$rep/panel" >"$rep/comparison.json"
python3 -B "$d/last_slot.py" "$rep/panel" >"$rep/last_slot.json"
cat "$rep/comparison.json"
```

For the original local-libm mode the collection command was
`python3 -B run.py BINARY NEW_OUTPUT panel`, followed by
`python3 -B analyze.py NEW_OUTPUT NEW_AUDIT`. Use the same time and CPU
guards. Choose either this mode or the portable run. Do not mix the
schedules. On the original host the supplementary portable analysis matched
all source row hashes and regenerated the summary, per-case table and witness
records byte for byte without rerunning the fits.

## Evidence layout

- `runs.jsonl.gz` preserves the scheduled order, training hashes, target
  text, row IDs, seeds and stdout for each executed policy. The two pool
  lines list indices in affine order. For an index q the main term is
  `q // 46` and the side is `q % 46`, where 45 means no side. Indices
  refer to the corresponding group in `library.tsv.gz`, starting at zero.
- Each trial stores its index, within-group zero-based affine rank, affine
  and tangent scores, actual loss attempts, relative residuals before and
  after reconstruction, final L2, reconstruction evaluations, start, refit
  and final expression. Final lines include the chosen trial and the internal
  timings. Comparisons use process CPU including startup.
- `scores.jsonl.gz` records split hashes and the selected expression's
  training, interpolation, outside and probe MSEs. Only actual returned
  models are scored. A missing model counts as a miss.
- `per_case.csv` expands the shared baseline into the six policies.
  `inherited=1` denotes a shared B result. `before_proof` refers to the
  selected trial immediately before coefficient reconstruction. `slot` and
  `shortlisted` use the coefficient-erased shape proxy. Costs include B.
- `targets/*.f64` store the generated synthetic labels, little-endian
  binary64, in schedule then row order. These supplementary files were
  reconstructed from the generator after the panel and verified against
  every original split hash. The coordinates come from the deterministic
  fixture generator. `portable.py pack NEW_DIRECTORY` recreates these files
  only when the original input hashes match.
- `witnesses.json` contains interval outcomes for physical returns. The
  interval checker's own unresolved status provides no proof. See
  `per_case.csv` for the combined classification.
- The fixed panel source and analysis were pinned at
  `e4b65599f4e7a60c6cc6f065929bcf6502435f68`. The diagnostics on
  capped fits, this reproduction guide and the result report are follow-up
  materials. The interval checker is part of the production base checkout.
- `runs.jsonl.gz` carries the eight trial records in policy order. In H,
  pair IDs repeat because slots 5–7 omit the offset of slots 2–4 (zero-based).
  `arms_match` checks the chosen trials against separately run T and Z
  records, including the actual pre-fit expression tree and fitted results.
- Three shifted families are positive controls. Their generating expressions
  have a true additive intercept. They are excluded from primary statistics.
  `shifted` and `shifted_pairs` in the summary report the 48 controls.

## Audit correction and exploratory calculation

The initial check on trial starts compared coefficient-erased algebraic
support to the library. It failed on zero-weight terms. The correction
verifies the AST for each basis expression before simplification, checks
the number and bounds of amplitudes, and verifies the presence or absence
of the intercept. To review the difference in the original analysis, run

```bash
git diff e4b65599f4e7a60c6cc6f065929bcf6502435f68 HEAD -- "$d/analyze.py" "$d/bindings.py" "$d/test_screen.py"
```

The corrected analysis leaves the support diagnostic, classifier,
thresholds, fitted choices and tests of the hypotheses unchanged. When the
pre-panel digest appears in the run metadata, the audit reads the exact
historical analyzer bytes from Git for that digest. The current analyzer
and imported helper are covered by the separate checksum manifest.

`last_slot.py` is a post-hoc replay. It selects a possible eighth trial
from the logged T and Z alternatives using only the preceding seven T
results. It performs no fitting or fresh assessment. Its decision is
described in the report and is outside all primary comparisons.
