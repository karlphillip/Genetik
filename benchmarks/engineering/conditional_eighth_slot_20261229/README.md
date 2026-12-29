# Reproduce the conditional last-slot benchmark

[Results](REPORT.md) · [Plan](PLAN.md) · [Case table](evidence/per_case.csv) · [ARM64 replay](JETSON_TASK.md)

The fixed source and plan are in commit
`d57bf28bbdd3cdceedeff1c7532a9eeec5040ad0`. The [Genetik base](https://github.com/karlphillip/Genetik/commit/7f9e845780d1c9442822dccf1d1a2b0dedd38aab)
provides the C++20 public headers and interval checker. Use this investigation
checkout, Linux, Bash, GCC and Python 3.11 or later. No separate dataset
download, service, privileged access or live competitive workload is needed.

## Verify the evidence offline

From the repository root, keep all published files read-only. Choose an
unused build directory in a separate worktree. These commands do no fitting.

```bash
set -euo pipefail
d=benchmarks/engineering/conditional_eighth_slot_20261229
b="$PWD/build/benchmarks/slot"
mkdir -p "$b"
work=$(mktemp -d "$b/verify.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$work/replay"
for file in per_case.csv summary.json witnesses.json; do
    cmp "$d/evidence/$file" "$work/replay/$file"
done
python3 -B "$d/diagnose.py" "$d/evidence" "$work/replay" > "$work/diag.json"
cmp "$work/diag.json" "$d/evidence/diag.json"
(cd "$d" && python3 -B -m unittest -v test_screen.Proof)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

With SymPy available, check the selected models using a second implementation
of rational algebra and independent binary64 expression evaluation.

```bash
python3 -B "$d/portable.py" crosscheck "$d/evidence" "$work/replay"
```

Compare with [cross.json](evidence/cross.json). The secondary check can
also expand exponentials. The predefined endpoint keeps them atomic. The
SymPy version and the final bits of floating-point results can differ
between systems. Report any classification change.

## Build and rehearse

These commands run a separate 15-case development set. They do not consume
any of the 480 panel IDs. The native contract checks forced last-slot cases
and the 60 possible random draws at every eligible pool size. The Python
suite includes prefix identity, trigger logic, input binding, zero-weight
basis verification, replay and tampered last-slot rejection.

```bash
bash "$d/build.sh"
"$b/screen" contracts
dev=$(mktemp -d "$b/disposable.XXXXXXXX")
rmdir "$dev"
timeout 115 python3 -B "$d/run.py" "$b/screen" "$dev" test
(cd "$d" && DEV_OUTPUT="$dev" timeout 75 python3 -B -m unittest -v test_screen)
```

The two multi-translation-unit API contracts can be run separately.

```bash
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik)
for suite in coefficient_reconstruction nonlinear_pair; do
    src="$suite"
    if [ "$suite" = nonlinear_pair ]; then src=nonlinear_pair_regression; fi
    timeout 240 g++ "${flags[@]}" "tests/$src.cpp" "tests/${suite}_peer.cpp" -o "$b/$suite"
    timeout 100 "$b/$suite"
done
```

## Portable run on a second host

Keep the published outputs intact. A replay of these IDs measures
portability and must not be added to the sample size. Use this mode once
for the host comparison. Preserve any incomplete schedule without retries.

```bash
rep=$(mktemp -d "$b/host.XXXXXXXX")
(ulimit -t 800; timeout -k 3 1200 python3 -B "$d/portable.py" run "$b/screen" "$rep/panel")
timeout 240 python3 -B "$d/portable.py" audit "$rep/panel" "$rep/audit"
python3 -B "$d/diagnose.py" "$rep/panel" "$rep/audit" > "$rep/diag.json"
python3 -B "$d/compare.py" "$d/evidence" "$rep/panel" > "$rep/comparison.json"
head -n 25 "$rep/comparison.json"
```

If SymPy is installed, also run
`python3 -B "$d/portable.py" crosscheck "$rep/panel" "$rep/audit"`.
Check each reported difference against the trial logs. The broad
`any_non_timing_field` flag includes intermediate diagnostics. Compare
starts, return decisions, work, expressions and scores separately.

The original x86-64 collection invoked `run.py BINARY NEW_OUTPUT panel`
with the same limits, followed by `analyze.py NEW_OUTPUT NEW_AUDIT`.
The original host generated labels locally. The supplemental portable
mode uses those stored binary64 targets and the deterministic coordinate
generator. All rows must regenerate the original split hashes.

## Reading the evidence

- `meta.json` includes the source and binary digests, compiler flags,
  architecture, resource use and the hash of the training log fixed before
  assessment. The timed runner includes serial child startup, training,
  fitting, scoring, the Python driver and compression.
- `runs.jsonl.gz` has the schedule, case identifiers, synthetic target text,
  training digest, shared uniform control draw, execution order, CPU,
  elapsed and full native outputs. The driver passes only the arm,
  draw and training rows to fitting. The draw is stored in the seed field.
- For each alternative, the first two output lines carry the shortlists.
  For term ID q, q // 46 selects the primary and q % 46 the partner in
  `library.tsv.gz`, with 45 denoting no partner. Each trial includes ID,
  affine rank, both ranking scores, attempts, relative residuals before
  and after reconstruction, final training L2, evaluations, and initial,
  fitted and reconstructed expressions. The final row records work and
  the winning slot, or -1 on refusal.
- `scores.jsonl.gz` binds four split hashes and independently measured
  errors to the selected expression of each actual return. The scorer
  sees the four splits only after all training choices have been saved.
  The four target files under `targets/` are little-endian binary64 values
  in scheduled order. They contain synthetic responses only.
- `per_case.csv` expands B's accepted results into all policies. Inherited
  results are flagged. A source slot of 7 means the original eighth slot.
  Slots 2 through 6 identify the earlier start reused without its intercept.
  All slot indices are zero-based. Work in the losses column is separate
  for B and each extension. Policy CPU includes B.
- `summary.json` has the fixed tests and acceptance decisions.
  `witnesses.json` records interval checks on the physical returns.
  `diag.json` describes which choices changed the result. Compatible
  denotes a coefficient-erased structure match and cannot prove identity.
  The diagnostics are follow-up calculations on the saved records only.

## Optional check of the old development archive

This part is independent of the 480-case panel. It only inspects the
previously saved, full six-pair intercept ablation. The two host archives
are the same inputs. Either one produces the same retrospective counts.
Using the previously published x86-64 commit from GitHub, from the root:

```bash
git fetch origin investigation/structural-confirmation-20261229
git show 06671e147434df313090b728a78a3ddd53d51ebf:benchmarks/engineering/structural_confirmation_20261229/evidence/runs.jsonl.gz > "$work/old.gz"
python3 -B "$d/development.py" "$work/old.gz" | cmp - "$d/evidence/development.json"
```

The alternative ARM64 blob is at
`179c5810cce7c021a0cbae6f4c0b7ad674f5089d:benchmarks/engineering/structural_confirmation_20261229/arm64-jetson/runs.jsonl.gz`.
The script checks either archive by SHA-256. It counts which capped
starts would have qualified with intercept removed. The random expectation
is the sum of qualifying fractions over triggered cases. The "any" count
uses the answer key and only describes opportunity. No such decision
enters the real policies.

The descriptive 95% intervals in `diag.json` resample pairs within each
primary family and coefficient stratum. Each of the 12 strata retains
28 cases. The seed is 741133. Endpoints are order statistics 250 and 9750
of 10,000 resampled net counts. Only the exact tests and acceptance
criteria in PLAN.md decide qualification.

## Focused sanitizer smoke

For this check use only the two disposable rows indicated below. It runs
separately because the instrumented binary needs a larger virtual address
space than the strict Release child limit. Use the same development output
and variables from the build commands above.

```bash
timeout 185 g++ -std=c++20 -O0 -g0 -DNDEBUG -ffp-contract=off -fno-fast-math \
  -pthread -Igenetik -fsanitize=address,undefined -fno-sanitize-recover=all \
  -fno-omit-frame-pointer -no-pie "$d/screen.cpp" -o "$b/screen-asan"
(
export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1
timeout 10 "$b/screen-asan" contracts
cd "$d"
python3 -B - "$b/screen-asan" "$dev" <<'PY'
import json, pathlib, subprocess, sys
from fixtures import rows
binary, dev = sys.argv[1:]
count = 0
for line in (pathlib.Path(dev) / "runs.jsonl").read_text().splitlines():
    r = json.loads(line)
    if r["name"] not in ("exp_contrast", "biased_product"):
        continue
    for arm in "LBTCRF":
        subprocess.run([binary, arm, r["seed"]], check=True, timeout=30,
                       input=rows(r["case"], r["target"], "train"), stdout=subprocess.DEVNULL)
    count += 1
if count != 2:
    raise RuntimeError("expected two disposable cases")
PY
)
```
