# Local replay

Use this branch and a separate read-only checkout of the archive at
`a52e8a8df26c7b87ee16af51ed75a37228c5ca79`. Both are based on
`28e9be6b5f930e6ea876e6fa4800df934cc769fb`. Set ARCHIVE_ROOT to that archive checkout and OUT to a new absolute scratch directory. Run in Bash from the root of this branch with GCC and Python 3.12 on Linux.

```bash
set -euo pipefail
d="$PWD/benchmarks/engineering/nonlinear_dictionary_20261225"
a="$ARCHIVE_ROOT/benchmarks/engineering/nonlinear_public_reserves_20261225"
test "$(git -C "$ARCHIVE_ROOT" rev-parse HEAD)" = a52e8a8df26c7b87ee16af51ed75a37228c5ca79
(cd "$a" && sha256sum --strict -c "$d/ARCHIVE.sha256")
(cd "$d" && sha256sum --strict -c SHA256SUMS)
mkdir "$OUT"
bash "$d/build.sh" "$PWD" "$OUT/bin"
python3 -B "$d/check.py" "$OUT/bin"
python3 -B "$d/fresh.py" schedule | cmp - "$d/schedule.tsv"
python3 -B "$d/replay.py" fit "$a" "$OUT/bin" "$OUT/replay"
python3 -B "$d/replay.py" score "$a" "$OUT/bin" "$OUT/replay"
python3 -B "$d/shadow.py" "$a" "$OUT/bin" "$OUT/replay"
python3 -B "$d/audit.py" "$a" "$OUT/bin" "$OUT/replay" > "$OUT/replay/summary.json"
diff -u "$d/results/summary.json" "$OUT/replay/summary.json"
```

The two replay scripts restrict each fit child to six CPU seconds. They refuse changed training bytes and never call evolutionary search. The disposable check separately uses public search on ID 117, validates all six target generators on IDs 120–125, exercises shadow parity and rejects altered output. The benchmark-local witness checker comes from the pinned archive.

For cross-toolchain replay, compare per-ID statuses and selected expressions in addition to the counts. Record any floating-point drift and retain both outputs. A changed identity binding, training hash or endpoint stops the audit. Never patch the archive. The X output has a constant internal seed tag of 0 because it has no seed input. The surrounding record binds its dataset hash. H shadow CPU excludes the cost of the archived prefix.
