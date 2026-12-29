# Last-slot displacement test

[Results](REPORT.md) · [Plan](PLAN.md) · [Decisions](evidence/per_case.csv) · [ARM64 task](JETSON_TASK.md) · [ARM64 qualification](arm64-jetson/REPORT.md)

The [frozen harness](https://github.com/karlphillip/Genetik/commit/eaf955b7ee97585a9fe09f200341f6dc6c37c513)
uses public Genetik headers from `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
The full checkout contains all fixed inputs for the new panel. Use a fresh
worktree of the published investigation branch, Linux, Bash, GCC and
Python 3.11 or later. Run from the repository root. All outputs below
stay in the build tree. No service or privileged access is needed.

## Check the archive offline

```bash
set -euo pipefail
d=benchmarks/engineering/last_slot_displacement_20261229
b="$PWD/build/benchmarks/stress"
mkdir -p "$b"
w=$(mktemp -d "$b/verify.XXXXXXXX")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$w/replay"
for f in per_case.csv summary.json witnesses.json; do
    cmp "$d/evidence/$f" "$w/replay/$f"
done
python3 -B "$d/displacement.py" "$d/evidence" "$w/replay" > "$w/loss.json"
cmp "$w/loss.json" "$d/evidence/displacement.json"
python3 -B "$d/guard.py" "$d/evidence" "$w/replay" > "$w/guard.json"
cmp "$w/guard.json" "$d/evidence/guard.json"
(cd "$d" && python3 -B -m unittest -v test_screen.Proof)
(cd benchmarks/engineering/equation_discovery_20261221/equation_witness && python3 -B -m unittest -v test_witness)
```

With SymPy installed, run the independent coefficient algebra and score check.
Compare classifications with [cross.json](evidence/cross.json). libm
and SymPy versions may affect last bits. The supplementary identity test
also expands exponentials.

```bash
python3 -B "$d/portable.py" crosscheck "$d/evidence" "$w/replay" > "$w/cross.json"
```

For the original x86-64 environment, `python3 -B "$d/qualify.py" verify`
regenerates training hashes and verifies the stopping rule on the rank
trace. The full trace contains the eight basis IDs per screen, even for
discarded pairs. Hash replay for those discarded inputs depends on the
original libm. Portable mode instead uses stored target bits for every
**selected** case, including all controls. The displacement audit checks
the actual T basis IDs against the pre-fit scan for each routed shifted
stress input, and reports any changes. Do not select a new panel on ARM64.

## Build and rehearse

```bash
bash "$d/build.sh"
"$b/screen" contracts
dev=$(mktemp -d "$b/disposable.XXXXXXXX")
rmdir "$dev"
python3 -B "$d/run.py" "$b/screen" "$dev" test
(cd "$d" && DEV_OUTPUT="$dev" python3 -B -m unittest -v test_screen)
```

A focused sanitizer smoke uses disposable ID 64000 and checks the T
prefix, G extra start and F retry. Each process has a separate 120-second
timeout. The instrumented binary needs a larger virtual address space
than the measured Release child cap. Record which stage times out, if any.
The following block also runs the two separate public API contracts in Release.

```bash
timeout 240 g++ -std=c++20 -O1 -g0 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie "$d/screen.cpp" -o "$b/screen-asan"
ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 python3 -B "$d/smoke.py" "$b/screen-asan"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik)
for suite in coefficient_reconstruction nonlinear_pair; do
    src="$suite"
    if [ "$suite" = nonlinear_pair ]; then src=nonlinear_pair_regression; fi
    timeout 240 g++ "${flags[@]}" "tests/$src.cpp" "tests/${suite}_peer.cpp" -o "$b/$suite"
    timeout 100 "$b/$suite"
done
```

## Portable live panel

Use the original CPU and time limits. Run the fixed panel once, saving
any failure. Use a fresh output directory and keep the published evidence
untouched. Training precedes all assessments. The new native fitter reads
training rows through standard input. It never sees the rank scan or
generating law. The scorer uses the public evaluator.

```bash
(ulimit -t 400; timeout -k 3 650 python3 -B "$d/portable.py" run "$b/screen" "$w/panel")
python3 -B "$d/portable.py" audit "$w/panel" "$w/audit"
python3 -B "$d/guard.py" "$w/panel" "$w/audit" > "$w/current-guard.json"
python3 -B "$d/displacement.py" "$w/panel" "$w/audit" > "$w/current-loss.json"
python3 -B "$d/compare.py" "$d/evidence" "$w/panel" > "$w/compare.json"
python3 -B "$d/portable.py" crosscheck "$w/panel" "$w/audit" > "$w/current-cross.json"
```

Read the full decision flags in compare.json. A difference in an
intermediate residual is distinct from a change in routing, basis IDs,
seed literals, winner, output or assessment. Also compare the per-case
proof and strict flags and the witness JSON. The guard audit checks every
actual G trial against T and F. The displacement file records the lost
admissions and the change in rankings across translations.

## Provenance

The original collection built the strict-Release binary once. Before
any scheduled fitting, it ran `python3 -B "$d/qualify.py" "$b/screen" "$d/selection.json"`
in the plan checkout without a selection file. The rank-only K mode
contains no fit call. Collection used `run.py BINARY OUTPUT panel` with
the original x86-64 generator followed by `analyze.py OUTPUT AUDIT`.
The original four native outputs are meta.json and the three gzip
files under evidence. The offline audit writes summary.json, per_case.csv
and witnesses.json. Running `portable.py pack` with an absent destination
repackages the target columns as little-endian binary64 after verifying
all original split hashes.

[predecessor.json](evidence/predecessor.json) is an offline calculation
on two published copies of the **same** 480 earlier cases. To verify it
using an existing checkout of either predecessor, set prior to the
directory containing its per_case.csv and runs.jsonl.gz, then run

```bash
python3 -B "$d/guard.py" "$prior" "$prior" > "$w/earlier.json"
cmp "$w/earlier.json" "$d/evidence/predecessor.json"
```

The two accepted archive pairs are hash-pinned in guard.py, at
[x86-64](https://github.com/karlphillip/Genetik/tree/d1e33642bec65f414376445204a6266e31cb161d/benchmarks/engineering/conditional_eighth_slot_20261229/evidence)
and [ARM64](https://github.com/karlphillip/Genetik/tree/0ddf762b35f7bb2a98b9268ec64008650b806fe2/benchmarks/engineering/conditional_eighth_slot_20261229/arm64-jetson).
G was never run on those cases. The script reuses F's actual final
trial when eligible and assigns no time estimate to this simulation.

## One-case regression, separate from the panel

The preselected investigation commit predates this diagnostic. The supplied
incident record can be checked without fitting using the first command.
The second command is the live, one-case ARM64 check after a Release build.
Run it before the portable panel. It uses stored binary64 target labels
and records every arm before accessing assessment targets. The original
five-policy executable can be tested using the optional trailing argument
`original` only with the exact archived x86-64 binary.

```bash
python3 -B "$d/reproducer.py"
timeout -k 3 90 python3 -B "$d/reproducer.py" "$b/screen" "$w/incident"
```

With the original x86-64 math library, replay the 15 rank-screen
associations, training log and witness disposition without refitting.

```bash
python3 -B "$d/counterexample.py" audit "$d/evidence/incident" > "$w/incident-audit.json"
cmp "$d/evidence/incident/audit.json" "$w/incident-audit.json"
```

`equivalent_starts.py` inspects the published x86-64 slot-seven and
slot-eight outcomes using SymPy. To audit live ARM64 results, pass the
new panel directory and the fresh crosscheck output.

```bash
python3 -B "$d/equivalent_starts.py"
python3 -B "$d/equivalent_starts.py" "$w/panel" "$w/current-cross.json"
```
