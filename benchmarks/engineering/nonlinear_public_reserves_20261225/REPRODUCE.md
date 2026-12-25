# Reproduction

Run on the Jetson with the pinned Genetik checkout and GCC 13.3.0. No Python
packages beyond the standard library are required. The initial reference
branch omitted this README-referenced file; this version records the actual
qualified and measurement commands.

```bash
set -euo pipefail
W=/path/to/Genetik-nonlinear-public-reserves-20261225
D="$W/benchmarks/engineering/nonlinear_public_reserves_20261225"
OLD=/path/to/Genetik-nonlinear-reserved-starts-20261225/benchmarks/engineering/nonlinear_reserved_starts_20261225
B=/path/to/absent/public-reserves-build
O="$D/results/raw/public-120"
S="$D/results/public-120-scores.tsv"

bash "$D/build.sh" "$W" "$B"
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -I"$W/genetik" -I"$D/frozen" "$D/candidate_stats.cpp" -o "$B/candidate_stats"
python3 -B "$D/qualify_pipeline.py" "$B" "$D/results/preflight-public-117" \
  "$D/results/preflight-public-117-scores.tsv"

# Archived audit only; does not launch a search.
"$B/draws" > "$B/archived-control-draws.tsv"
python3 -B "$D/audit.py" "$OLD/results" "$B/archived-control-draws.tsv" > "$B/audit.json"
cmp "$B/audit.json" "$D/audit.json"
python3 -B "$D/corners.py" "$OLD/results" "$B/fixtures" > "$B/corner-failures.tsv"
cmp "$B/corner-failures.tsv" "$D/corner-failures.tsv"

# Verify the frozen source manifest and fresh schedule before new IDs.
(cd "$W" && sha256sum -c "$D/SOURCE_SHA256SUMS.txt")
(cd "$B" && sha256sum -c "$D/BINARY_SHA256SUMS.txt")
python3 -B "$D/runner.py" schedule | cmp - "$D/schedule.tsv"
"$B/draws" --all 52618001 96 > "$B/fresh-operator-draws.tsv"

# The only scientific run. Do not retry IDs. The outer runner cap leaves the
# frozen completion reserve. Keep the system sequential as the runner does.
mkdir -p "$D/results/raw"
{ time -p python3 -B "$D/runner.py" run --bin "$B" --out "$O" --cpu 3000 --wall 4100 \
    > "$D/results/raw/public-120-runner.log" 2>&1; } \
  2> "$D/results/raw/public-120-outer-time.txt"
python3 -B "$D/runner.py" score --bin "$B" --out "$O" --scores "$S"
python3 -B "$D/analysis.py" "$S" > "$D/results/summary.json"
python3 -B "$D/postprocess.py" "$B" "$O" "$S" \
  "$B/fresh-operator-draws.tsv" "$D/results/postprocessed"
```

`audit.py` rechecks 360 archived rows and 96 replayed archived operator draws.
`corners.py` independently replays the archived axis and corner checks. The
default draw executable mode stays pinned to the old IDs; `--all` is used only
after the new searches are frozen and records the three control operations for
each fresh product dataset. `postprocess.py` rescored the search return and
postprocessor choices only after selection, parses final expression node/depth
counts with Genetik's parser, runs fixed wrong-law controls, and applies the
copied one-sided interval witness checker.

Qualification uses only fixture ID 117, not present in the scheduled IDs. It
calls the exact production runner/scorer functions on four child processes,
and checks public search, final refinement, identity and training-score joins,
nonfinite outputs, and the final row schema. The fixed interface and runner
contract tests also run in `build.sh`.

The compiled programs are excluded from Git. Hashes of the exact source,
headers, schedule, and pre-run binaries are recorded in
`SOURCE_SHA256SUMS.txt` and `BINARY_SHA256SUMS.txt`; raw outcomes and every derived table are
checksummed in `results/SHA256SUMS.txt`.
