# Build recipe

The ordinary search executable is compiled against the frozen `base_sha` headers, and the opt-in executable is compiled against this task branch. Both use the same search driver source, compiler, optimization, and strict floating-point options. The base executable is stored beside the task build outputs but gets its headers from a separate checkout.

From the task worktree root, set `BASE_REPO` to a clean checkout at the recorded base SHA and run:

```sh
mkdir -p build/mutation
printf '%s\n' "$(git -C "$BASE_REPO" rev-parse HEAD)"
g++ -std=c++20 -O2 -fno-fast-math -ffp-contract=off -I"$BASE_REPO/genetik" research/rational_denominator_mutation_followup_20261201/source/run_search.cpp -o build/mutation/genetik-search-base-v2
g++ -std=c++20 -O2 -fno-fast-math -ffp-contract=off -Igenetik -DGENETIK_ENABLE_RATIONAL_MUTATION=1 research/rational_denominator_mutation_followup_20261201/source/run_search.cpp -o build/mutation/genetik-search-proposal-v2
```

The command output must show the exact base SHA in `plan/study-protocol.json`. The frozen bounded-program identity records both executable SHA-256 values, source hashes, Python version, compiler version, and environment.
