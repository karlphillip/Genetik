# Reconstructing coefficients in a fitted expression

Use `reconstructCoefficients()` when a fitted expression already has a
useful structure and you have a reason to expect simple coefficients.
For example, it can replace `0.625000000000003 * sin(0.500000000000004 * x0)`
with `0.625 * sin(0.5 * x0)` if training error strictly improves.

This optional C++20 postprocessor uses the training rows supplied by the
caller. It never runs a search or receives a reference equation. Neither
`symbolicRegression()` nor [nonlinear pair fitting](NONLINEAR_PAIR_REGRESSION.md)
invokes it automatically. If fitting declines, there is no expression to
reconstruct. It cannot supply missing variables or operators.

## First use

Link [Genetik::Genetik](PACKAGING.md) and include
[`CoefficientReconstruction.hpp`](../genetik/CoefficientReconstruction.hpp).
The [complete quickstart](../examples/quickstarts/coefficient_reconstruction.cpp)
uses a deterministic sine fixture. With an existing `RegressionProblem`,
`Expression` and `ExpressionGrammar`, the call is

```cpp
const CoefficientReconstructionConfig options{
    CoefficientReconstructionPolicy::combined, grammar};
const auto result = reconstructCoefficients(training, incumbent, options);
const auto* replacement = result.replacementExpression();
const Expression& model = replacement ? *replacement : incumbent;
```

With a successful nonlinear pair fit, pass `*problem` for `training`
and `*fit.expression` for `incumbent`. Use the same grammar. Keep
assessment data outside the training problem. Score held-out observations
only after choosing the final model.

The configuration borrows its grammar. Pass a named grammar and keep it
alive and unchanged while the configuration is in use. The problem,
incumbent and optional cancellation context must remain alive throughout
the synchronous call. The result owns its trial expressions. The pointer
from `replacementExpression()` borrows from that result and is null when
the caller should retain the incumbent. Calling this accessor on a temporary
result is disabled. Copy `model` to an `Expression` for independent ownership.

## Selecting a model

Choose a `CoefficientReconstructionPolicy` explicitly.

| Policy | Proposed coefficient values |
|---|---|
| `rational` | Nearby fractions with positive denominator at most 32 |
| `hundredths` | Nearby integer multiples of 0.01 |
| `combined` | All rational trials followed by all hundredths trials |

Each family starts from the original typed tree at absolute radii 1e-14,
1e-12, 1e-10 and 1e-8, in order. All eligible constants can change together.
A proposal never becomes the input to the next radius. Exact duplicate
representations of the incumbent and earlier trials in the same family
are skipped. The two families may independently propose the same model.
Only neutral literal offsets in sums and differences can disappear. Zero
multipliers retain their operands and the associated domain checks.
Materialized proposals must round-trip through the public parser.

The supported problem is the native, unweighted mean-squared-error
`RegressionProblem` with 1–3 variables and 1–4,096 training rows.
The expression must use the same schema and have at most 31 nodes, depth
eight and absolute literal values at most two. Stricter problem limits,
including arithmetic cost, apply. Supported operators are addition,
subtraction, multiplication, sine, cosine, exponential, log and square
root. Each operator in the incumbent must appear in the grammar. The
grammar's terminal seeds do not restrict fitted values. Custom operators
and derived problem types are unsupported. Grammar validation caps the
lists at 32 operators, 256 constants, 16 entries in each integer exponent
list and 256 real exponents before applying the ordinary grammar rules.

A trial must produce finite valid predictions on the training rows and
finite probes of the observed input box. These probes include its center,
corners, and applicable individual and joint signed-zero substitutions.
The trial must also have valid native MSE. The admission criterion is

```text
L2(prediction - target) / L2(target) <= maxRelativeResidual
```

Both norms use iterative `std::hypot` in row order. For a zero target norm,
only zero residual passes. A zero tolerance also requires zero residual,
even when squaring a small error would underflow. Among admitted trials,
a replacement must have **strictly lower training L2** than the best model
so far, starting with the incumbent. Exact ties keep the earlier choice.
The incumbent may exceed the admission threshold and still be retained if
nothing improves it. The native MSE reported for each valid score is
computed by `RegressionProblem::measure()`.

## Interpreting a result

`coefficientReconstructionReasonName(result.reason)` returns a stable
diagnostic string. The public enum is `CoefficientReconstructionReason`.

| Reason | Meaning |
|---|---|
| `improved` | The result owns a selected replacement. |
| `unchanged` | No admissible trial strictly improved the original. |
| `unsupported` | The problem, grammar, operator or expression falls outside the supported envelope. |
| `invalidConfig` | The policy, tolerance, proposal limit or grammar is invalid. |
| `invalidIncumbent` | The original failed the checked training evaluation or finite probes. |
| `budget` | A resource check stopped the call. |
| `cancelled` | A cooperative stop was observed. |

Only `improved()` permits replacement. A refusal does not establish that
the original is valid. Inspect optional `baseline` and `selected` before
using them. They record the verdict, L2, relative residual and MSE. Use
`source` to distinguish the original, rational and hundredths choices.
The first `work.proposals` elements of `trials` record retained trials.
A stop can leave the last trial without a score. A present score with
verdict `invalid` has no usable numeric fields. A zero target with a
nonzero residual can produce an infinite relative residual. Operational
exceptions such as allocation failure propagate.

## Budgets and cancellation

| Setting | Default | Scope |
|---|---:|---|
| `maxRelativeResidual` | 1e-12 | Finite, nonnegative admission threshold |
| `maxProposals` | 8 | Retained trials across both families |
| `maxEvaluations` | 100,000 | Explicit training predictions, finite probes and native MSE rows |
| `maxWorkUnits` | 4,000,000 | Deterministic work charges including proposal construction |
| `maxEstimatedScratchBytes` | 65,536 | Estimated temporary payload only |
| `cancellation` | `nullptr` | Borrowed `ExecutionContext` |

**The scratch estimate does not enforce a hard allocation or RSS ceiling.**
It models fixed scratch, four logical token buffers, subtree sizes and a
validation stack, text allowance and two evaluation stacks. It excludes
parser internals, excess capacity, allocator metadata, exceptions and
runtime storage. `work.retainedNodeBytes` separately counts logical result
nodes and subtree sizes. The result object's fixed storage and caller
inputs are separate. The estimate can vary by ABI.

**Cancellation can wait for an entire native MSE pass of up to 4,096 rows.**
The implementation checks for a stop before each charged block, after each
native pass and before successful completion. The native pass reserves
its full work and row allowance on entry. `work.lossRows` counts rows
actually attempted, including a partial pass ending in mathematical
invalidity. Both exhaustion and cancellation discard provisional winners
and restore the original metrics when available.

Proposal limits above eight are invalid. Zero stops before evaluation.
At a smaller positive limit an additional distinct proposal may be
generated and deduplicated before the storage check stops the call.
`work.evaluations()` counts attempted predictions across both scoring
passes and the probes. `work.units.total()` records a separate algorithmic
charge. Units do not predict runtime or machine instruction counts.
Fixed-size shape checks and result construction are outside this model.

For dimension d, original node count n and trial node count m, the charges
below are checked before the corresponding block. List names denote sizes.
A failed operation retains its charge. A denied block does not start.

| Block | Work units |
|---|---|
| Grammar validation | 1 + constants + 2 × operators + real exponents + exponents² + negative exponents² |
| Copy and check the incumbent | 1 + n × (2 + operators) |
| Initialize bounds and compute the center | 1 + d each |
| Scan one training row | 1 + 2d |
| Generate a proposal | 1 + n × (1 + n + denominator count), with 32 or 1 denominators |
| Construct, print, reparse and compare | 1 + 68m |
| Each duplicate comparison | 1 + m |
| Predict one training or probe row | 1 + d + evaluated node count |
| Native MSE | 1 + training row count × prediction units |

## Limits of the evidence

This operation changes model predictions. Removing a zero offset can
change signed-zero behavior. Finite probes cannot certify the entire
domain. Strong training agreement does not prove a generating equation,
uniqueness, extrapolation or noise robustness. Continuous coefficients
may have no useful nearby simple representation. The same strict binary64
build assumptions as [ordinary expressions](EXPRESSIONS.md) apply.
