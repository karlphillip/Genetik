# Native reconstruction of fitted coefficients

The benchmark-local header implements the proposal discussed in the
[ARM64 report](https://github.com/karlphillip/Genetik/blob/e1f78e104802df1e90c464dad2c6cb9c349625a7/benchmarks/engineering/nonlinear_pooled_confirmation_results_20261228/REPORT.md).
The [prospective protocol](PROTOCOL.md) tests the C++ port alongside the
reference Python policies. The harness adapts the study at
d917975eeb82be2e59c161a2e8cc929d34656e98. Its 240 saved fit outputs are
for regression checks only.

## Contract

```cpp
using namespace reconstruction;
auto result = reconstructCoefficients(*problem, incumbent, {Policy::combined, grammar});
const auto& selected = result.replacement
    ? *result.trials[*result.replacement].expression : incumbent;
```

The caller owns the training problem, grammar, incumbent and optional
cancellation context. The result owns every constructed trial, including
the replacement when present. The caller must keep both result and original
alive while borrowing the selected expression. Use selected metrics only
when present. A budget stop or cancellation clears the provisional winner,
retains work so far and falls back to the unchanged incumbent. The result
distinguishes unchanged, improved, invalid, unsupported, exhausted and
cancelled outcomes. A caller with no fitted expression skips reconstruction.

Only exact native unweighted MSE problems are supported. This prototype
handles 1–3 variables, up to 4,096 training rows, at most 31 nodes,
depth eight, absolute constants at most two and the supported A/R/D/U
operator subset allowed by the caller's grammar. Grammar constants are
terminal generation seeds, not a closed list of fit values. The supported
operators are addition, subtraction, multiplication, sin, cos, log, sqrt
and exp. R uses a maximum denominator of 32 and D uses hundredths.
Both use the four frozen radii. All trials derive from immutable typed
postfix nodes. Exact signed zeros are retained in factors. Only neutral
literal offsets may be dropped. Every materialized trial is reparsed
and its representation checked. Mathematical value changes are intentional.

The opt-in policies are rational, hundredths and combined. Fixed small
bounds, proposal/evaluation caps and the public training MSE constrain
the work. The scratch check counts the fixed algorithm scratch and two
logical postfix buffers. It is **not a hard total byte ceiling**. Parser
and evaluation allocations, result expressions and allocator overhead
are outside this count. Cancellation is checked between evaluations and
around the native MSE pass, which may finish before a stop is observed.
Finite training probes and observed-box corners do not prove global domain
validity. The prototype is separate from the public installation, fitter
and symbolicRegression. No new default behavior is proposed here.

## Reproduce

From the repository root in an isolated checkout of the published study,
set GENETIK_DATA_ROOT to an existing durable data directory. Use a fresh
destination once. The earlier reference branch must be available to git
for the archived comparison. If necessary fetch it from origin.

```bash
set -euo pipefail
src=benchmarks/engineering/native_coefficient_reconstruction_20261228
bin="$PWD/build/benchmarks/native"
out="${GENETIK_DATA_ROOT:?}/native-coefficient-116000000-$(uname -m)"
git rev-parse HEAD
g++ --version
python3 --version
cd "$src"
sha256sum --strict -c SHA256SUMS
timeout 150 bash build.sh "$bin"
timeout 30 "$bin/contracts"
export GENETIK_FIXTURES="$bin/fixtures"
timeout 60 python3 -B -m unittest -v test_audit test_runner test_pool
old=d917975eeb82be2e59c161a2e8cc929d34656e98
pkg=benchmarks/engineering/nonlinear_pooled_confirmation_20261228
git show "$old:$pkg/evidence/records.json.gz" > "$bin/old.json.gz"
timeout 240 python3 -B native.py "$bin/fixtures" "$bin/old.json.gz"
timeout 600 python3 -B confirm.py train "$bin/fixtures" "$out"
sha256sum "$out"/{freeze.json,training.jsonl}
timeout 600 python3 -B confirm.py score "$bin/fixtures" "$out"
timeout 600 python3 -B confirm.py verify "$bin/fixtures" "$out"
python3 -B audit_results.py "$out" "$out/records.json.gz"
python3 -B audit_results.py "$out/records.json.gz"
```

The archived regression does not call the fitter. Its trial-score comparison
is deliberately exact on the reference host. On another host disclose any
differences from the x86 archive, including last-bit score differences.
The fresh confirmation requires exact agreement between native and Python
on the same host. Seed streams and generated IDs are disjoint from prior
studies. With an unsuccessful scheduled call, preserve all outputs and do
not replace or repeat the ID. The freeze binary field hashes the compact JSON
array of the fixture and driver SHA-256 digests, including final LF.

For separate instrumentation tests from this benchmark directory use the
same source revision and the following commands.

```bash
flags=(-std=c++20 -pthread -O1 -g0 -ffp-contract=off -fno-fast-math -fno-omit-frame-pointer -I../../../genetik)
g++ "${flags[@]}" -fsanitize=address,undefined contracts.cpp link.cpp -o "$bin/asan"
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 timeout 60 "$bin/asan"
g++ "${flags[@]}" -fsanitize=thread contracts.cpp link.cpp -o "$bin/tsan"
TSAN_OPTIONS=halt_on_error=1 timeout 60 "$bin/tsan"
```
