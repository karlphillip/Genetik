# Reproduce the x86-64 engineering check

Run from the root of this investigation branch with Bash, Python 3.12 and GCC 14.2. The benchmark only uses the repository's synthetic engineering archives. It never invokes a fitter or the genetic algorithm. The script checks the hashes of both result archives and of the source of the row generator before creating input records.

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
d=benchmarks/engineering/deterministic_postprocessing_20261230
mkdir -p build/benchmarks
b=$(mktemp -d build/benchmarks/fold.XXXXXX)
limit() { (ulimit -t "$1"; shift; timeout "$@"); }
flags=(-std=c++20 -pthread -DNDEBUG -fno-fast-math -ffp-contract=off -Igenetik -Wall -Wextra -Wpedantic)
(cd "$d" && sha256sum --strict -c SHA256SUMS)
limit 100 130 python3 "$d/inputs.py" "$b/input.tsv"
for f in contracts replay; do
    limit 150 200 g++ "${flags[@]}" -O3 "$d/$f.cpp" -o "$b/$f"
done
limit 100 130 "$b/contracts"
limit 100 130 "$b/contracts" oracle | limit 100 130 python3 "$d/audit.py" oracle
limit 100 130 "$b/replay" "$b/input.tsv" "$b/outputs.tsv" "$b/times.tsv"
limit 100 130 python3 "$d/audit.py" "$b/outputs.tsv" "$b/times.tsv" >"$b/summary.json"
cmp "$d/results/outputs.tsv" "$b/outputs.tsv"
limit 100 130 python3 "$d/audit.py" "$d/results/outputs.tsv" "$d/results/times.tsv" >"$b/offline.json"
cmp "$d/results/summary.json" "$b/offline.json"
```

The timing file and the cost block of the newly measured summary are host and run dependent. Omit the last argument to the C++ replay to check outputs without timing. The archive comparison is intentionally strict. Different standard libraries or libm versions could change input draws, arithmetic or printing. Investigate such differences separately.

For the sanitizer pass, continue in the same shell after completing the timing run.

```bash
export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1
export UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
for f in contracts replay; do
    limit 150 200 g++ "${flags[@]}" -O1 -g1 -fno-omit-frame-pointer \
        -fsanitize=address,undefined -no-pie "$d/$f.cpp" -o "$b/$f-san"
done
limit 180 240 "$b/contracts-san"
limit 180 240 "$b/replay-san" "$b/input.tsv" "$b/sanitized.tsv"
cmp "$b/outputs.tsv" "$b/sanitized.tsv"
```

The `outputs.tsv` operations column counts arithmetic operations during the training and test predictions, including repeated rows, excluding stress probes. The output source-index mapping and prediction bits are checked live. The independent Python audit compares the emitted trees with the original archive, recomputes rational values for each collapsed arithmetic region, checks whole-equation witnesses on arithmetic expressions, and summarizes the recorded timings.
