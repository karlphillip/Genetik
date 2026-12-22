#!/usr/bin/env bash
# From the Genetik checkout, run bash <path>/replay.sh [parent directory].
set -euo pipefail
probe=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd "$probe/../../.." && pwd)
if (( $# > 1 )); then
    echo "Usage: bash replay.sh [existing output parent]" >&2
    exit 2
fi
parent=$(cd -- "${1:-${TMPDIR:-/tmp}}" && pwd)
out=$(mktemp -d "$parent/genetik-compact.XXXXXXXX")
echo "Replay directory: $out"
(cd "$probe" && sha256sum --check SHA256SUMS)
cd "$root"
unset PYTHONOPTIMIZE
compiler=${CXX:-g++}
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -Igenetik)
{
    uname -sm
    "$compiler" --version
    python3 --version
    printf '%s\n' "${flags[*]}"
} > "$out/build.txt"
# Fixture generation writes alongside the generator. Work only on a copy.
cp "$probe"/{make_fixture.py,compact_probe.cpp,support.cpp} "$out/"
python3 -B "$out/make_fixture.py"
for t in compact_probe support; do
    "$compiler" "${flags[@]}" "$out/$t.cpp" -o "$out/$t"
    "$out/$t" > "$out/$t.tsv"
done
python3 -B "$probe/audit.py" "$out/compact_probe.tsv" "$out/witnesses.jsonl" "$out/support.tsv" | tee "$out/summary.txt"
if python3 -B -c 'import sympy' 2>/dev/null; then
    python3 -B "$probe/crosscheck.py" "$out/support.tsv" | tee "$out/crosscheck.txt"
else
    echo "Optional SymPy check skipped. The exact Fraction audit ran."
fi
echo "Replay directory: $out"
