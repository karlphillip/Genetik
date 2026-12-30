#!/usr/bin/env bash
# Build the archived training program plus two conditional rescue routes.
set -euo pipefail
d=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$d" rev-parse --show-toplevel)
source_rev=96f52b6b03299b4dd7035abe90a74f471785b77e
base=7f9e845780d1c9442822dccf1d1a2b0dedd38aab
out=${1:?pass a new output directory}
mkdir "$out"
out=$(cd "$out" && pwd)
git -C "$repo" archive --prefix=genetik/ "$base:genetik" | tar -xf - -C "$out"
git -C "$d" show "$source_rev:benchmarks/engineering/guarded_intercept_20261230/screen.cpp" > "$out/screen.cpp"
for name in fixtures.py controls.json; do
    git -C "$d" show "$source_rev:benchmarks/engineering/guarded_intercept_20261230/$name" > "$out/$name"
done
cd "$out"
echo '53571314614467748aa902f26a9e50747b821a82d006954d4677cbf56738026c  screen.cpp' | sha256sum --strict -c -
patch -p1 --fuzz=0 --batch --forward < "$d/worker.patch"
python3 -B "$d/instrument.py" screen.cpp
flags=(-std=c++20 -O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic -Werror -I"$d" -Igenetik)
"${CXX:-g++}" "${flags[@]}" "$d/selector_test.cpp" -o selector_test
./selector_test
"${CXX:-g++}" "${flags[@]}" screen.cpp -o worker
./worker contracts
sha256sum worker screen.cpp selector_test
