# Does adding two candidates also change the search trajectory?

This experiment isolates the random engine state at the end of initialization. It uses the public C++20 symbolic regression API at Genetik commit `af87452c95fe24a72ca93553be9a0dd29b75bac8`. See [JETSON_TASK.md](JETSON_TASK.md) for the next investigation.

## Mechanism

In [SymbolicRegression.hpp](../../../genetik/SymbolicRegression.hpp) the initial population loop calls `initializeFrom` for each supplied expression. It calls `initialize(random.engine())` for each ordinary slot. The former accepts a supplied expression without drawing from the search engine. The latter constructs a random expression with a variable number of random draws. See [ExpressionVariation.hpp](../../../genetik/ExpressionVariation.hpp).

## Controls

Each of 20 seeds is tested at three and five dimensions. The population has 48 individuals. This synthetic control disables fitting and stops at generation zero. It uses the default arithmetic grammar, a serial run context and simple supplied variables to isolate the effect of occupying two slots. It runs five cases per seed and dimension.

| Case | Intervention | Observed on x86-64 |
|---|---|---|
| Ordinary | No provider | Reference |
| Empty | Provider returns a resource fallback with no expressions | Raw and prepared text and engine state equal ordinary in 40/40 |
| Inserted | Supply two variables in slots 0 and 1 | Slots 2–47 match ordinary slots 0–45, and the engine state differs in 40/40 |
| Aligned | Generate and discard two ordinary individuals before supplying the same variables | Slots 2–47 match ordinary slots 2–47 and engine state matches in 40/40 |
| Replay | Supply the two ordinary individuals consumed during alignment | Raw and prepared text and engine state equal ordinary in 40/40 |

Engine equality compares the complete `std::mt19937` state. The reference table contains one row per seed and dimension. A one denotes a passed check including the expected engine **difference** for the inserted case.

The effect is relevant when comparing runs that supply different candidate counts. When two providers both supply two candidates, their slot counts alone do not explain a difference. Equal seeds still constitute a valid paired policy comparison. The aligned control isolates a mechanism. Subsequent fitness, stopping and selection may cause streams to diverge again. Preserve the released random draw policy. Any extra diagnostic work belongs in reported costs.

## Reproduce from the checkout root

```bash
set -euo pipefail
d=benchmarks/engineering/polynomial_challenger_20261222
out=$(mktemp -d)
g++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -fno-fast-math -pthread \
    -Igenetik "$d/initialization_alignment.cpp" -o "$out/alignment"
"$out/alignment" > "$out/replay.tsv"
diff -u "$d/alignment_x86_64.tsv" "$out/replay.tsv"
```

The published results were produced with GCC 14.2 on x86-64. This probe measures neither compact-constructor quality nor final search accuracy. It cannot determine the cause of the reported Jetson regressions.
