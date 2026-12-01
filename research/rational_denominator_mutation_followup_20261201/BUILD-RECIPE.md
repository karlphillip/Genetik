# Reproduce the mutation prototypes

This evidence PR adds no public mutation option. Both experimental implementations
remain available at their exact source revisions in this branch history:

- Whole-offspring prototype: `d02b2eca3e401994dd8f825a78ad5a51118041d1` (`genetik/ExpressionVariation.hpp`).
- Parent-preserving correction: `4dda7b4549cd7e7da5190498093b1030e0d67e47` (`genetik/ExpressionVariation.hpp`).

After fetching the merged branch history from a clean checkout, build each
prototype from its own complete source revision. The benchmark driver, training
inputs, and original compiler flags are present at both revisions. The commands
use the full object IDs from this branch history.

```sh
set -eu
ROOT=$(git rev-parse --show-toplevel)
mkdir -p "$ROOT/build/mutation-reproduction"
git worktree add --detach "$ROOT/build/mutation-reproduction/whole-offspring" d02b2eca3e401994dd8f825a78ad5a51118041d1
git worktree add --detach "$ROOT/build/mutation-reproduction/parent-preserving" 4dda7b4549cd7e7da5190498093b1030e0d67e47

cd "$ROOT/build/mutation-reproduction/whole-offspring"
g++ -std=c++20 -O2 -fno-fast-math -ffp-contract=off -Igenetik \
  -DGENETIK_ENABLE_RATIONAL_MUTATION=1 \
  research/rational_denominator_mutation_20261201/source/run_search.cpp \
  -o "$ROOT/build/mutation-reproduction/genetik-search-whole-offspring"

cd "$ROOT/build/mutation-reproduction/parent-preserving"
g++ -std=c++20 -O2 -fno-fast-math -ffp-contract=off -Igenetik \
  -DGENETIK_ENABLE_RATIONAL_MUTATION=1 \
  research/rational_denominator_mutation_followup_20261201/source/run_search.cpp \
  -o "$ROOT/build/mutation-reproduction/genetik-search-parent-preserving"
```

The first revision's driver is
`research/rational_denominator_mutation_20261201/source/run_search.cpp`; the
second revision's driver is
`research/rational_denominator_mutation_followup_20261201/source/run_search.cpp`.
The first revision contains the original whole-offspring behavior. The second
contains the selected-subtree splice correction. The frozen screen itself used
the executables identified by SHA-256 in `plan/study-protocol.json`; these
commands reproduce the respective implementations from the recorded source
revisions, not the target run.
