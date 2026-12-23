# Standalone quadratic equation proposal probe

This directory contains an engineering-only C++ header, deterministic test
driver, archived-input replay, and sanitized evidence. Nothing here is included
from `genetik/`, is part of the production API, or changes any default.

The fitter receives only a `RegressionProblem`, its grammar and explicit
resource configuration. It has no test observations, workload labels, target
equations, or evolutionary RNG. It proposes a bounded degree-two polynomial
using two training-only least-squares solves. A single shared-factor form is
tried only when the direct ranked scaffold exceeds the expression-node limit
by exactly two nodes. The resulting tree is fitted again and evaluated through
Genetik's checked expression path. Every accepted proposal must pass a strict
training residual relative to centered response variation. All other cases
abstain with an explicit reason.

`allowOneSharedFactor=false` is a diagnostic control for differential replay.
It is not a search-policy configuration. The 64 MiB workspace and 100M work
unit ceilings are hard caps in the prototype.

## Reproduce on ARM64/GCC 13

Run from the repository root in an optimized strict-FP build environment:

First reassemble and replay the supplied pinned factor probe from its
unchanged predecessor commit; the audit script verifies source hashes and the
replay output must match the retained changed-row file byte for byte:

```sh
set -eu
task=benchmarks/engineering/quadratic_factor_probe_20261223
src=benchmarks/engineering/quadratic_confirmation_20261223
tmp=$(mktemp -d)
git archive --format=tar b6f4b527c9ad38681257d9de6e1feb3ef0bfb749 "$src" > "$tmp/source.tar"
mkdir "$tmp/source"
tar -xf "$tmp/source.tar" -C "$tmp/source"
python3 -B "$task/reference/prepare.py" "$tmp/source/$src" "$tmp/assembled.cpp"
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik -I"$tmp/source/$src" -I"$task/reference" "$tmp/assembled.cpp" -o "$tmp/probe"
python3 -B "$task/reference/audit.py" "$tmp/source/$src" "$tmp/probe" "$tmp/changed.tsv"
cmp "$task/reference/changed.tsv" "$tmp/changed.tsv"
g++ -std=c++20 -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik "$task/reference/factor_test.cpp" -o "$tmp/factor-test"
"$tmp/factor-test"
```

Then compile and run the standalone fitter, archived 280-case replay and
existing two-variable rational comparison:

```sh
task=benchmarks/engineering/quadratic_factor_probe_20261223
mkdir -p "$task/results"
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik -I"$task" "$task/standalone_test.cpp" -o /tmp/qf-test
python3 "$task/measure_process.py" --stdout "$task/results/standalone.tsv" \
  /tmp/qf-test > "$task/results/standalone-process.json"
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
  -Igenetik -I"$task" "$task/archived_q_replay.cpp" -o /tmp/qf-archive
python3 "$task/measure_process.py" /tmp/qf-archive \
  "$task/reference/fresh_q_supports.tsv" "$task/results/archived_q_replay.tsv" \
  49480d3794dc361035de72de0eaaa412b6d3d069 \
  > "$task/results/archive-process.json"
python3 "$task/exact_polynomial_check.py" "$task/results/archived_q_replay.tsv" \
  > "$task/results/exact-polynomial-dispositions.tsv"
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -Igenetik \
  "$task/rational_compare.cpp" -o /tmp/qf-rational
python3 "$task/measure_process.py" /tmp/qf-rational \
  > "$task/results/rational-compare-process.json"
```

Sanitizer qualification uses the same deterministic test driver. The test's
global allocation counter is disabled because ASan owns allocation tracking;
its assertions remain active:

```sh
g++ -std=c++20 -O1 -g -DQF_DISABLE_ALLOC_COUNTER \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  -ffp-contract=off -fno-fast-math -pthread -Igenetik -I"$task" \
  "$task/standalone_test.cpp" -o /tmp/qf-asan
ASAN_OPTIONS=detect_leaks=0 /tmp/qf-asan
```

Leak detection is disabled for this container run; ASan and UBSan remain
enabled. The Python process wrapper records the child process CPU, elapsed
time, and peak RSS. The test's allocation hook separately measures live C++
`new`/`delete` bytes. That hook does not count direct `malloc`, mmap, or runtime
allocator metadata, so it is not presented as total process memory.

See [REPORT.md](REPORT.md) for measurements and interpretation. `reference/`
retains the assignment and required raw predecessor records; `results/` holds
the exact replay and probe outputs.
