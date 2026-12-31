# Reproduce local qualification

Run from the repository root on Linux with GCC, CMake, and Python 3.
Compilation and tests use strict floating-point options from `Genetik::Genetik`.

## Release contracts and replay

```bash
cmake -S . -B build/release -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_TESTING=ON -DGENETIK_BUILD_TESTS=ON -DGENETIK_BUILD_EXAMPLES=ON
cmake --build build/release --target genetik_nonlinear_composition_tests \
  genetik_nonlinear_composition_quickstart -j2
ctest --test-dir build/release --output-on-failure \
  -R '^genetik_nonlinear_composition_'

python3 benchmarks/engineering/nonlinear_composition_public_api_20261230/replay_164.py \
  build/release/nonlinear_composition_replay \
  build/release/composition-replay-164
```

The replay worker can be built with:

```bash
g++ -std=c++20 -O2 -ffp-contract=off -fno-fast-math -pthread \
  -Wall -Wextra -Wpedantic -Werror -Igenetik \
  benchmarks/engineering/nonlinear_composition_public_api_20261230/replay_public_api.cpp \
  -o build/release/nonlinear_composition_replay
```

## Focused existing regression suite

```bash
cmake --build build/release --target \
  genetik_coefficient_reconstruction_tests \
  genetik_guarded_coefficient_refinement_tests genetik_nonlinear_pair_tests \
  genetik_quadratic_polynomial_tests genetik_final_refinement_tests \
  genetik_concurrency_tests genetik_fitting_tests genetik_symbolic_tests -j2
ctest --test-dir build/release --output-on-failure -R \
  'genetik_(nonlinear_pair_contracts|quadratic_polynomial_contracts|coefficient_reconstruction_contracts|guarded_coefficient_refinement_contracts|fitting_contracts|symbolic_contracts|final_refinement_contracts|concurrency_contracts|nonlinear_composition_)'
```

## ASan/UBSan and TSan

See the exact strict-FP compiler flags and runtime options in `REPORT.md`.
The successful configuration is GCC `-O1`, ASan+UBSan with leak detection
explicitly disabled and fail-fast checks enabled. TSan is a separate build.
GCC 13 emits unrelated `-Wmaybe-uninitialized` diagnostics in existing
expression headers for the `-O1` TSan command; the qualified local command
uses `-Wno-error=maybe-uninitialized` without suppressing the warnings.

## Installed-package test on the Jetson

The repository test uses a 300-second timeout for each subprocess. For the
known Jetson package-build timeout, use a fresh temporary copy outside the
source tree and make these substitutions, each exactly once:

```python
"def run(args,fail=False):" -> "def run(args,fail=False,limit=300):"
"process.communicate(timeout=300)" -> "process.communicate(timeout=limit)"
"limit300s" -> "limit{limit}s"
"run([a.cmake,'--build',directory,'-j2'])" ->
    "run([a.cmake,'--build',directory,'-j2'],limit=1200)"
```

Keep the original source checkout as `--source`, and use a new workspace whose
final component is `genetik-delivery-fixture`. This local copy preserves every
assertion and all package/relocation tests; it does not change tracked timeout
or hosted CI settings.

## Retained inputs

The replay reference archives are `reference/smoke/records.jsonl.gz` and
`reference/extra/records.jsonl.gz`. Inputs are regenerated only from the
committed deterministic `fixtures/fixtures.py` and checked against both
archived training digests before each API call. The exact raw public replay is
under `results/replay/`.
