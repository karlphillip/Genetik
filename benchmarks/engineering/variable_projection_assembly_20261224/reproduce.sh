#!/usr/bin/env bash
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
base="$repo/benchmarks/engineering/variable_projection_assembly_20261224"
audit="$repo/benchmarks/engineering/assembly_pair_audit_20261224"
tmp=$(mktemp -d)
if [[ ${KEEP_OUTPUT:-0} == 1 ]]; then echo "replay_dir=$tmp"; else trap 'rm -rf "$tmp"' EXIT; fi

(
  cd "$base/archive"
  sha256sum -c ../SOURCE-SHA256SUMS
)
flags=(-std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread)
g++ "${flags[@]}" -I"$repo/genetik" "$audit/columns.cpp" -o "$tmp/columns"
OPENBLAS_NUM_THREADS=1 python3 -B "$audit/audit.py" \
  --results "$base/archive" --columns "$tmp/columns" --trials "$tmp/pair-audit-replay.tsv" \
  > "$tmp/pair-audit-replay.txt"
cmp "$audit/audit.txt" "$tmp/pair-audit-replay.txt"
python3 - "$audit/trials.tsv" "$tmp/pair-audit-replay.tsv" <<'PY'
import csv, sys
old = list(csv.reader(open(sys.argv[1]), delimiter="\t"))
new = list(csv.reader(open(sys.argv[2]), delimiter="\t"))
assert len(old) == len(new) == 641
changes = []
for i, (a, b) in enumerate(zip(old, new), 1):
    if a != b:
        changes.append((i, a, b))
        assert len(a) == len(b) == 8
        assert a[:7] == b[:7], (i, a[:7], b[:7])
assert len(changes) == 1, f"unexpected pair TSV differences: {len(changes)}"
row, a, b = changes[0]
assert a[0:3] == ["2026128101", "2", "4"] and row == 333
print("pair_audit_summary=byte_identical; rows=640; score_and_association_differences=0; coefficient_text_ulp_differences=1")
PY

g++ "${flags[@]}" -I"$repo/genetik" "$base/assembly_refine.cpp" -o "$tmp/assembly_refine"
mkdir "$tmp/refine"
"$tmp/assembly_refine" "$tmp/pair-audit-replay.tsv" "$tmp/refine"
python3 -B "$base/validate_results.py" "$tmp/refine"
python3 -B "$base/thresholds.py" "$base/archive/assembly-raw.tsv"
(cd "$base" && python3 -B test_thresholds.py -v)
python3 -B "$base/witness_final.py" "$tmp/refine"
python3 - "$base/results" "$tmp/refine" <<'PY'
import csv, pathlib, sys
committed, replay = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
for name, timed in (("frozen-pairs.tsv", set()),
                    ("batch-results.tsv", {"cpu_s", "elapsed_s"}),
                    ("d-steps.tsv", {"cpu_s", "elapsed_s"}),
                    ("final-results.tsv", {"cpu_s"}),
                    ("reference-targets.tsv", set()),
                    ("witnesses.jsonl", set())):
    a, b = committed / name, replay / name
    if name.endswith(".tsv"):
        aa = list(csv.DictReader(a.open(), delimiter="\t")); bb = list(csv.DictReader(b.open(), delimiter="\t"))
        assert len(aa) == len(bb), (name, len(aa), len(bb))
        for i, (x, y) in enumerate(zip(aa, bb), 1):
            # D_cpu is selected by a measured process-CPU ceiling. Small OS
            # timing jitter can change the last eligible trace counter, so
            # compare its resulting model exactly but not that trace index.
            variable = ({"attempts", "proposals", "accepted", "rejected", "qr_solves",
                         "qr_work_units", "term_row_evaluations", "public_score_rows"}
                        if name == "batch-results.tsv" and x.get("arm") == "D_cpu" else set())
            for k in x:
                if k not in timed and k not in variable:
                    assert x[k] == y[k], (name, i, k, x[k], y[k])
    else:
        assert a.read_text() == b.read_text(), name
print("deterministic_outputs=pass (timing fields excluded)")
PY
