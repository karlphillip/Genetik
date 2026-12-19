# Constructive initial expressions

Genetik can optionally construct a small set of training-ranked mathematical
expressions before ordinary symbolic evolution. This is an opt-in
`InitialExpressionProvider`; it does not change the default initializer or the
genetic algorithm.

The provider deterministically enumerates small feature templates allowed by
the supplied grammar, evaluates them on training rows, samples feature-product
candidates from a local RNG stream, screens bounded equation combinations by
training loss, and returns at most the requested number of expressions.
Evolutionary initialization fills the remaining population in the usual way.
Independent test data is never passed to the provider.

```cpp
#include <ConstructiveInitializer.hpp>

ConstructiveInitializerConfig initializer;
initializer.seed = 12345;
initializer.maximumFeatureNodes = 6;
initializer.maximumFeaturePool = 320;
initializer.retainedProducts = 96;
initializer.randomPairFraction = 0.25;
initializer.beamWidth = 4;

auto provider = constructiveInitialExpressionProvider(grammar, initializer);
search.initialExpressionSlots = 2;
search.maximumInitializerWorkUnits = initializer.maximumWorkUnits;
auto result = symbolicRegression(problem, search, random, {}, provider);
```

`initialExpressionSlots` controls how many initial positions can be supplied;
the other positions use ordinary random initialization. The provider seed is
independent of the search RNG, so provider sampling itself does not advance the
search stream. Filling slots does reduce how many ordinary random initial
expressions are generated, so later search RNG use can differ from a baseline
run; that is part of opting into a different initializer. Its feature-node,
pair, workspace, and work limits are explicit in
`ConstructiveInitializerConfig`. If an input exceeds a bound, the provider
returns an empty batch with `resource_limit`, allowing the search to continue
with its ordinary random population. Invalid candidate expressions are
rejected by Genetik's normal checked evaluator.

Feature enumeration uses the configured terminal closest to `1.0` as its
single representative constant (so the default grammar still uses `1.0`).
When only continuous constants are configured, it uses the value nearest
`1.0` within the configured interval. Fitted coefficients are bounded by the
problem's `maxAbsConstant`; if a coefficient exceeds that limit, that equation
candidate is skipped. The provider returns `unsupported_grammar` when its
required additive/multiplicative construction operators are unavailable. Work,
feature-count, pair-count, and temporary-memory preflights include conservative
bounds for enumeration, feature scoring, pair sampling, beam fitting and
workspace storage; exceeding any declared limit returns an empty
`resource_limit` batch before the corresponding expensive stage starts.
`beamWidth` is bounded to 64 to keep its intermediate expansion and size
arithmetic finite.

The initializer uses training information to rank features and equations, so
it can favor expressions that match the training sample. It is an optional
search heuristic, not evidence that a selected expression is symbolically
equivalent to a target. Evaluate generalization on data kept separate from
training.

Runnable example: `examples/quickstarts/constructive_initializer.cpp`.
