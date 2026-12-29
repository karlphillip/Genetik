# Reproduction commands (ARM64)

Run from the root of the pinned checkout. Do not rerun the live panel when
reproducing only the offline analysis: the original panel was executed once
and its raw outputs are preserved under `arm64-jetson/evidence/`.

```bash
set -euo pipefail
d=benchmarks/engineering/adaptive_retry_20261229
b="$PWD/build/benchmarks/adaptive"
mkdir -p "$b"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
python3 -B "$d/portable.py" audit "$d/evidence" "$b/replay-published"
for f in per_case.csv summary.json witnesses.json; do
  cmp "$d/evidence/$f" "$b/replay-published/$f"
done
python3 -B "$d/account.py" "$d/evidence" "$b/replay-published" > "$b/recount-published.json"
cmp "$d/evidence/recount.json" "$b/recount-published.json"
```

The separately linked preceding evidence is checked with:

```bash
python3 -B "$d/check_controls.py" \
  /home/karlphillip/workspaces/Genetik-conditional-eighth-slot-20261229/benchmarks/engineering/conditional_eighth_slot_20261229/evidence \
  /home/karlphillip/workspaces/Genetik-last-slot-displacement-20261229/benchmarks/engineering/last_slot_displacement_20261229/evidence
```

That command reports all 17 insufficient-slack records and the one
last-slot incident verified. The historical opportunity replay is:

```bash
python3 -B "$d/opportunity.py" \
  /home/karlphillip/workspaces/Genetik-conditional-eighth-slot-20261229/benchmarks/engineering/conditional_eighth_slot_20261229/evidence \
  /home/karlphillip/workspaces/Genetik-last-slot-displacement-20261229/benchmarks/engineering/last_slot_displacement_20261229/evidence > "$b/opportunity.json"
cmp "$b/opportunity.json" "$d/evidence/opportunity.json"
```

Build and disposable qualification:

```bash
bash "$d/build.sh"
"$b/screen" contracts
dev=$(mktemp -d "$b/disposable.XXXXXXXX"); rmdir "$dev"
timeout 120 python3 -B "$d/run.py" "$b/screen" "$dev" test
# Use an absolute path because the unittest command changes directories.
dev=$(realpath "$dev")
(cd "$d" && DEV_OUTPUT="$dev" timeout 120 python3 -B -m unittest -v test_screen test_account)
bash "$d/checks.sh" release
```

The repository sanitizer helper has a 120-second subprocess timeout. This
host needed a larger diagnostic timeout for its instrumented fitter. The
qualification used an untracked `/tmp` copy with only that timeout changed:

```bash
tmp=$(mktemp -d /tmp/adaptive-asan-smoke.XXXXXXXX)
sed 's/timeout=120/timeout=300/' "$d/smoke.py" > "$tmp/smoke_extended.py"
bash "$d/checks.sh" sanitize  # contracts pass; original T call times out at 120 s on this ARM64 host
PYTHONPATH="$PWD/$d" ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 \
  timeout -k 3 1500 python3 -B "$tmp/smoke_extended.py" "$b/screen-asan"
```

The extended disposable smoke returned T/G/J/F in 124.311/124.328/127.818/
126.356 seconds; it did not alter candidate sources, coefficients, policy,
fixtures, or public limits.

The frozen live schedule was run exactly once with the following command
(the `panel` directory was absent before the run):

```bash
(ulimit -t 800; timeout -k 3 1200 python3 -B "$d/portable.py" run \
  "$b/screen" "$b/panel")
python3 -B "$d/portable.py" audit "$b/panel" "$b/audit"
python3 -B "$d/account.py" "$b/panel" "$b/audit" > "$b/recount.json"
python3 -B "$d/compare.py" "$d/evidence" "$b/panel" > "$b/comparison.json"
python3 -B "$d/portable.py" crosscheck "$b/panel" "$b/audit" > "$b/cross.json"
```

The retained raw files in `arm64-jetson/evidence/` are sufficient to rerun
all analysis without repeating any fit. `SHA256SUMS` binds the published
ARM64 artifacts.
