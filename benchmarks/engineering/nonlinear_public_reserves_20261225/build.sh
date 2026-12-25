#!/usr/bin/env bash
# build.sh <Genetik checkout> <new output directory>
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$1")
out=$(realpath -m "$2")
mkdir "$out"
flags=(-std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread "-I$root/genetik" "-I$D/frozen")
g++ --version
for name in draws fixtures public_probe contracts; do
    g++ "${flags[@]}" "$D/$name.cpp" -o "$out/$name"
done
"$out/contracts"
python3 -B "$D/test_driver.py" "$out/public_probe"
python3 -B "$D/test_runner.py" "$out"
python3 -B "$D/test_postprocess.py"
python3 -B "$D/runner.py" schedule | cmp - "$D/schedule.tsv"
