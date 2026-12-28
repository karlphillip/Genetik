# Supplementary coefficient control

This is a distinct 48-case engineering check. The original 240-case benchmark
is complete. Its generator and the earlier generator both use the continuous
switch default for regime 4 and then perturb one coefficient. The sentence
in PROTOCOL.md describing a perturbed dyadic was my error. None of the 48
nominal near-grid datasets in the first execution had a free coefficient
within even 1e-8 of a denominator-at-most-32 value. A continuous perturbation
cannot stress the intended rounding boundary. Keep the 240 primary records,
including those controls, intact. Do not silently substitute rows, re-fit old
IDs, or recompute the primary statistics with these additional cases.

Before drawing these controls, fix the following disjoint revision. Take the
eight regime-4 replicates of each of the six families in the 98000000 ID
block. Draw every free coefficient as an integer from 5 through 14 divided
by 16. Perturb exactly one by plus or minus 1e-10 with the existing stream.
Keep both log shifts fixed. Use the same binary build flags, thresholds,
timing boundaries, six-second solve limit, 480-second per-stage CPU stop,
600-second outer elapsed cap, training-only policies, frozen decisions,
checks and no-retry rule. Verify the true distances from the grid after
training. The supplement uses a generated source in a separate build
directory so the 240-case generator and program stay unchanged.

Report all 48 outcomes, all changes in R relative to A, the count of selected
expressions that equal the unperturbed dyadic law under the restricted test,
and all lost A identities, strict hits, new invalids or exterior error
increases. No newly selected wrong dyadic identity, new invalid or lost A
hit is desirable. A refusal supplies no opportunity to test snapping.
This post hoc check cannot change the original decision or count as a
preregistered component of it. The generic summarizer intentionally labels
any non-primary schedule smoke_only. Use control.json for these diagnostics.

Run from the benchmark directory with a distinct GENETIK_DATA_ROOT output.

```bash
set -euo pipefail
bin="$(git rev-parse --show-toplevel)/build/benchmarks/identity-control"
out="${GENETIK_DATA_ROOT:?}/near-grid-98000000-$(uname -m)"
mkdir -p "$bin"
python3 -B control/control.py prepare "$bin/fixtures.cpp"
timeout 150 g++ -std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off -fno-fast-math \
  -Wall -Wextra -Wpedantic -I"$(git rev-parse --show-toplevel)/genetik" \
  "$bin/fixtures.cpp" -o "$bin/fixtures"
timeout 600 python3 -B control/control.py train "$bin/fixtures" "$out"
timeout 600 python3 -B control/control.py score "$bin/fixtures" "$out"
timeout 600 python3 -B control/control.py verify "$bin/fixtures" "$out"
```
