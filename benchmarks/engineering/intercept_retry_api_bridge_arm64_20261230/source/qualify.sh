#!/usr/bin/env bash
# Engineering parity only. Never invoke the archived training schedule.
set -euo pipefail
export LC_ALL=C
unset PYTHONOPTIMIZE
here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
cd "$repo"
base=7f9e845780d1c9442822dccf1d1a2b0dedd38aab
archive=f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93
package=benchmarks/engineering/intercept_retry_confirmation_arm64_20261230
out=${1:?pass a new output directory}
mkdir "$out"
out=$(cd "$out" && pwd)
mkdir -p build/benchmarks
work=$(mktemp -d "$repo/build/benchmarks/bridge.XXXXXXXX")
stage=$work/frozen/stage
ref=$work/reference
git cat-file -e "$base^{commit}"
git cat-file blob "$archive:$package/build_frozen.sh" > "$work/build_frozen.sh"
git archive --prefix=frozen/ "$archive:$package/frozen" | tar -xf - -C "$work"
export CXX=${CXX:-g++}
"$CXX" --version
python3 --version
git rev-parse HEAD
bash "$work/build_frozen.sh" "$ref"
(cd "$here/x86_64" && sha256sum --strict -c SHA256SUMS)
flags=(-std=c++20 -fno-fast-math -ffp-contract=off -pthread -Wall -Wextra -Wpedantic
       -Werror -I"$here" -I"$ref/genetik")
release=(-O3 -DNDEBUG)
printf '%s\n' '#include "Composition.hpp"' \
  'auto bridgeAddress() { return &genetik_experiment::fitNonlinearComposition; }' > "$work/other.cpp"
"$CXX" "${flags[@]}" "${release[@]}" "$here/contracts.cpp" "$work/other.cpp" -o "$work/contracts"
timeout 60 "$work/contracts"
"$CXX" "${flags[@]}" "${release[@]}" "$here/worker.cpp" -o "$work/candidate"
(cd "$work" && sha256sum candidate reference/worker reference/screen.cpp > "$out/build.sha256")

for suite in smoke extra; do
    python3 -B "$here/verify.py" "$stage" "$here/x86_64/$suite"
    more=()
    if [[ $suite == extra ]]; then more=(--extra); fi
    python3 -B "$here/compare.py" "$stage" "$ref" "$work/candidate" "$out/$suite" "${more[@]}"
    gzip -n -9 "$out/$suite/records.jsonl"
    python3 -B "$here/verify.py" "$stage" "$out/$suite"
done

san=(-O0 -g0 -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all)
"$CXX" "${flags[@]}" "${san[@]}" "$here/contracts.cpp" -o "$work/san-contracts"
timeout 120 "$work/san-contracts"
"$CXX" "${flags[@]}" "${san[@]}" "$here/worker.cpp" -o "$work/san-worker"
# Exercise the successful profiled route with instrumented code using engineering inputs.
python3 -B - "$ref" "$work/san-worker" "$out/extra/records.jsonl.gz" <<'PY'
import gzip, json, subprocess, sys
sys.path.insert(0,sys.argv[1])
import fixtures

count=0
with gzip.open(sys.argv[3],"rt") as records:
    for row in map(json.loads,records):
        if row["build"]!="candidate" or row["policy"]!="S":
            continue
        lines=row["stdout"].splitlines()
        if not any(s.startswith("profile\t") for s in lines) or lines[-2].endswith("\t."):
            continue
        case=row["case"]
        data=fixtures.rows(case,fixtures.law(case,row["family"],row["grid"]),"train")
        result=subprocess.run([sys.argv[2],"S"],input=data,stdout=subprocess.PIPE,timeout=120,check=True)
        if result.stdout.decode().splitlines()[:-1]!=lines[:-1]:
            raise SystemExit(f"instrumented retry differs on {case}")
        print("Instrumented retry matched",case)
        count+=1
        if count==2:
            break
if not count:
    raise SystemExit("No successful profiled retry exercised")
PY
(cd "$out" && sha256sum build.sha256 */* > SHA256SUMS && sha256sum --strict -c SHA256SUMS)
