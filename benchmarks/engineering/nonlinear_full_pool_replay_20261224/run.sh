#!/bin/bash
set -euo pipefail
d=$(cd "$(dirname "$0")" && pwd)
src=$(realpath "$1")
inc=$(realpath "$2")
work=$(realpath "$3")
mkdir "$work"
cd "$work"
python3 -B "$d/prepare.py" "$src" .
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread -I"$inc" -I"$src")
g++ "${flags[@]}" pairs.cpp -o pairs
g++ "${flags[@]}" refit.cpp -o refit
g++ "${flags[@]}" -I"$d" cached.cpp -o cached
for cap in 32 0 cached fast32; do
    program=pairs
    limit=$cap
    if [[ $cap == cached ]]; then program=cached; limit=0; fi
    if [[ $cap == fast32 ]]; then program=cached; limit=32; fi
    mkdir "cap$cap"
    cd "cap$cap"
    for family in 0 1; do
        for i in {1..20}; do
            seed=$((2026127200 + family * 1000 + i))
            (ulimit -t 25; timeout 45s "../$program" "$family" "$seed" "$src/traces/$seed.trace.tsv" . "$limit") >> ranks.tsv
        done
    done
    awk 'FNR==1 && NR!=1 {next} {print}' pair-slots-*.tsv > slots.tsv
    (ulimit -t 45; timeout 90s ../refit slots.tsv > fits.tsv)
    tail -n +2 fits.tsv | cut -f1,19 | (ulimit -t 10; timeout 20s ../refit --score > scores.tsv)
    cd ..
done
(ulimit -t 25; timeout 60s python3 -B "$d/analyze.py" "$src" "$work" "$work/results") | tee summary.txt
