# Explicit nonlinear composition fitting

`fitNonlinearComposition()` is an optional deterministic fitter for callers
who explicitly request one narrow nonlinear composition family. It is
independent of `symbolicRegression()`: it does not start an evolutionary
search, modify a population, consume random numbers, or fall back to another
solver.

## Quickstart

```cpp
#include "NonlinearCompositionRegression.hpp"

ExpressionGrammar grammar;
grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                     ExpressionKind::Multiply, ExpressionKind::Sin,
                     ExpressionKind::Cos, ExpressionKind::Exp,
                     ExpressionKind::Log, ExpressionKind::Sqrt};
auto problem = RegressionProblem::create(trainingRows, {31, 8, 2.0});
auto result = fitNonlinearComposition(problem, grammar);
if (result.succeeded()) {
    std::cout << result.expression->toString()
              << " mse=" << *result.trainingMse
              << " relative residual=" << *result.relativeResidual << '\n';
} else {
    std::cout << nonlinearCompositionFitReasonName(result.reason) << '\n';
}
```

See the complete [runnable quickstart](../examples/quickstarts/nonlinear_composition.cpp).
The caller supplies training rows only. Do not select or refit this result with
held-out observations.

## Supported family

The fitter requires the native `RegressionProblem` type, exactly three input
variables and exactly 128 unweighted mean-squared-error training rows. Inputs
must be finite and have magnitude at most one. Targets must be finite and have
magnitude at most `1e8`. Constant responses and numerically vanishing
candidate columns are refused.

The fixed dictionary starts from the three variables and their six degree-two
monomials. It screens transformed individual terms, transformed sums and
products, using the original enumeration order and affine/tangent ranking. The
operator productions required in the caller's `ExpressionGrammar` are `Add`,
`Multiply`, `Sin`, `Cos`, and `Exp`. Additional caller operators do not broaden
the dictionary. The fitter uses its fixed coefficient and expression envelope:
31 nodes, depth 8, constants within `[-2, 2]`, and at most 30 arithmetic
operations. The caller's `RegressionProblem` limits must allow that envelope.

This model family does not cover arbitrary composition. In particular, a
cubic argument inside a sine is outside the dictionary. A returned fit is a
numerical training result, not a proof of equation identity, general domain
validity, or extrapolation accuracy.

## Policy and result

The default `NonlinearCompositionFitPolicy` is
`residualRankedProfiledRetry`. Both policies first run the same eight ordinary
starts. If none is admitted, both can run the qualified offset-free retry.
The original policy then stops. The default policy can instead choose one
eligible exhausted start by its post-reconstruction training relative residual
and perform one profiled-intercept retry. Earlier start slots win exact score
ties. An admitted ordinary result is never displaced by a retry.

The fitter returns an owned `Expression` only for `accepted`. All refusal
reasons, including cancellation or resource exhaustion, return no provisional
expression. `trainingMse` and `relativeResidual` are populated only when a
winner is returned. Admission requires a reconstructed model with training
relative residual at most `1e-12`.

The config can refuse when the caller's allowed screening visits, estimated
screen bytes, fit attempts, reconstruction units or reconstruction evaluations
are below the fixed policy's requirements. Larger settings do not expand the
search. Invalid grammars and unsupported problems have typed reasons. Bad
allocation failures and unexpected operational exceptions propagate.

## Work, memory and cancellation

`NonlinearCompositionFitWork` exposes only stable caller-facing accounting:

- `screenVisits` counts feature-pair screening visits charged by the fixed
  policy.
- `starts` counts fitting starts entered, including a start interrupted before
  it completes.
- `fitLossAttempts` counts native training-loss attempts charged by entered
  starts, including the last bounded callback of an interrupted fit.
- `reconstructionEvaluations` and `reconstructionUnits` are the corresponding
  cumulative coefficient-reconstruction charges across entered starts; partial
  work remains reported when cancellation or a resource refusal interrupts a
  start.
- `estimatedScreeningWorkspaceBytes` is the fixed modeled payload required by
  screening. It is reported even when preflight refuses before screening starts.

For preflight refusal, no fitting start or screening visit has begun; the
workspace estimate still describes the requirement that failed the configured
ceiling. A cancellation or later budget refusal retains work already charged,
but the result contains no provisional expression. These counters describe
algorithmic work, not CPU-time guarantees.

The screening workspace figure is an ABI-dependent modeled payload, not a hard
cap on all allocations or process RSS. It excludes allocator metadata,
implementation-specific excess capacity, input and result objects,
stack/runtime overhead, native LM storage and other unmodeled temporary
allocations. Detailed LM/profile/Jacobian and feature-construction diagnostics
used by qualification remain internal and are not part of the supported API.
The retained 164-call public API differential replay uses the corrected
`benchmarks/engineering/nonlinear_composition_public_api_20261230/replay_public_api_surface_correction.cpp`
worker with `replay_164.py`. It opts into the private detailed trace; ordinary
API calls use the compile-time no-op observer and do not collect those
profiling counters. From the repository root:

```bash
g++ -std=c++20 -O2 -ffp-contract=off -fno-fast-math -pthread -Wall -Wextra \
  -Wpedantic -Werror -Igenetik \
  benchmarks/engineering/nonlinear_composition_public_api_20261230/replay_public_api_surface_correction.cpp \
  -o /tmp/nonlinear_composition_replay
python3 benchmarks/engineering/nonlinear_composition_public_api_20261230/replay_164.py \
  /tmp/nonlinear_composition_replay /tmp/composition-replay-164
```

The implementation retains the qualified limits: 52,992 screening visits,
eight ordinary starts, at most one conditional retry, 128 loss attempts per
start, and 1,152 combined fitting attempts. Each LM call retains its native
100-million mathematical-operation and 64 MiB workspace ceilings. Coefficient
reconstruction uses cumulative caller allowances, with native per-start
ceilings of 4 million work units, 100,000 evaluations and 65,536 estimated
scratch bytes.

The `ExecutionContext` pointer is borrowed for the synchronous call and must
outlive it. Cancellation is cooperative and polled between bounded work
regions; it does not impose a wall-time deadline and can arrive after the final
publication poll. Partial work is retained on cancellation or resource
refusal. No provisional expression escapes those outcomes. Independent calls
own their fitting and scratch state; the input problem is immutable.

Genetik expression evaluation requires native IEEE binary64 and strict
floating-point compilation. Link the normal `Genetik::Genetik` CMake target so
its `-fno-fast-math` and `-ffp-contract=off` requirements are applied.
