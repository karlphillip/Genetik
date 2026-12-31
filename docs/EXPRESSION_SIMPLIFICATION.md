# Deterministic expression simplification

`ExpressionSimplification.hpp` provides an explicitly invoked, deterministic
postprocessing pass over one immutable `Expression`. It does not call
`symbolicRegression()`, refit constants, re-score a model, consume random state,
or change search/checkpoint behavior. The caller chooses the expression and
grammar before calling it.

```cpp
#include <ExpressionSimplification.hpp>

ExpressionGrammar grammar;
grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
const auto source = /* a validated Expression in this grammar */;

// Default: fold only exact arithmetic on the stored binary64 literals.
auto result = simplifyExpression(source, grammar);
if (result.succeeded()) {
    std::cout << result.expression->toString() << '\n';
    std::cout << result.work.foldedOperations << " operators folded\n";
}

ExpressionSimplificationConfig numerical;
numerical.policy = ExpressionSimplificationPolicy::checkedBinary64;
auto fasterNumericalCopy = simplifyExpression(source, grammar, numerical);
```

## Policies and meaning

`exactArithmetic` is the default. It considers only constant-only `+`, `-`,
`*`, and `/` nodes. A node is replaced only if the operation's mathematical
result on the exact real values of its stored binary64 operands is itself
exactly representable as the produced binary64 result. The check handles
subnormal significands and cancellation without assuming a decimal spelling is
an exact rational. It does not reassociate an expression. A division by either
signed zero, nonfinite intermediate, or inexact operation remains in the tree.
For every replaced region this preserves the represented real arithmetic
expression, and it stores the same binary64 result bits for that operation.
It is not a proof that the expression matches a data-generating equation.

`checkedBinary64` is opt-in and numerical. For a constant-only subtree it uses
the same checked scalar kernels and operation order as Genetik's expression
evaluator. It can fold built-in arithmetic, integer and real powers, elementary
and special functions, and ternary built-ins when the evaluator returns a
finite valid value. It is not a real-function equivalence policy: rounding a
constant expression to one binary64 literal can change the real-valued
function. The retained engineering corpus includes arithmetic-only whole-tree
counterexamples; for example, folding
`1.8125 - ((-0.25) / 1.4052793664897685)` to
`1.990400569780991` changes its exact rational value. Low sampled or training
error cannot establish mathematical identity.

The retained rational audit found five record witnesses across four original
expressions at `(x0,x1) = (1/8,1/4)` (one expression appears in both A and B):

| Record | Original exact rational value | Checked-folded exact rational value |
|---|---|---|
| mixed / 142000006 / C | `15827633367087990539909491007014617597253380919/513454523758032654321255691349880203429808177152` | `21998007767887344446058182983979516328813831/713623846352979940529142984724747568191373312` |
| mixed / 142000025 / C | `5025187279898144379693191537084129/166153499473114484112975882535043072` | `35706103175656840903/1180591620717411303424` |
| mixed / 142000039 / C | `10113409597328488453375875789345605/332306998946228968225951765070086144` | `4938188279945550999413446224785/162259276829213363391578010288128` |
| log/radical / 142040025 / A and B | `72599539/54788096` | `12221862170591724083/9223372036854775808` |

Neither policy folds variable-dependent operations, removes a variable because
it is multiplied by zero, reassociates operators, or evaluates custom scalar
callbacks. Custom operators are refused before callback invocation. Invalid or
nonfinite constant-only operations are kept intact so later evaluation
preserves the original domain-invalidity behavior. Valid intermediate values
outside the output-literal bounds can still be used by a parent constant
operation; they are not materialized by themselves.

## Grammar, ownership, and limits

The source expression must be admissible under the supplied
`ExpressionGrammar` and its own `ExpressionLimits`. Every operator must be in
the grammar. `Powi` and `NegativePowi` metadata must be allowed by the grammar.
When `powerExponentsAreConstants` is true, `Pow` must have a literal constant
as its right operand in the *input* tree. A simplification cannot hide a source
grammar violation. Custom expression nodes are unsupported. New folded
constants must satisfy both the expression's `maxAbsConstant` and the
configurable inclusive `minimumFoldedConstant` / `maximumFoldedConstant`
interval. The grammar's `constants` vector is a source for generated terminal
choices; as with the existing `ExpressionVariation::grammarAccepts`, derived
folded constants need only satisfy the expression's constant bound.

`foldedConstantsOutsideBounds` counts each successfully folded constant-only
operation result that is outside the configured folded-literal interval or the
expression's `maxAbsConstant`. It counts intermediate results too, even when a
later parent operation consumes that value and folds to a permitted literal.
For example, with a magnitude limit of 2, checked folding of `(2 + 2) - 2`
returns the valid constant `2` and records one out-of-bounds intermediate
result (`4`). The counter describes fold events, not just out-of-range literals
in the returned expression.

`inexactArithmeticOperations` reports constant-only arithmetic operations for
which the exact-arithmetic policy found that the exact real result of the
stored binary64 operands was not exactly representable by the binary64
operation result. Exactness classification is performed only by the
`exactArithmetic` policy; `checkedBinary64` performs evaluator-compatible
binary64 folding without classifying exactness and leaves this counter at zero.
For example, exact folding retains `(0.1 + 0.2)` and reports one inexact
operation, while checked folding replaces it with the same-host rounded binary64
result and reports zero inexactness classifications.

Defaults cap input trees at 100,000 nodes, reserve at most 1,000,000
deterministic work units, and admit a modeled workspace up to 64 MiB. A
preflight refusal returns `resourceLimit` with no expression or source map.
`estimatedPeakWorkspaceBytes` conservatively models simultaneously live
source/output node buffers, output ownership/validation storage and the source
map. It is an estimate of algorithm-owned vector payload, not a hard allocator
limit and not a process-RSS guarantee. Allocator metadata, implementation
over-allocation, caller-owned expression storage and runtime-library internals
are excluded. Allocation and other operational exceptions propagate normally.

`reservedWorkUnits` is the preflight reservation: twice the input node count
(input traversal plus maximum output validation) plus the source expression's
arithmetic cost. It is a deterministic upper-bound accounting unit, not CPU
time. A resource limit below that reservation refuses before traversing the
tree. `visitedInputNodes`, `foldedOperations`, exactness/invalidation/bounds
counters, and node counts describe completed work; a grammar refusal after the
walk begins can report partial input visits but never returns a provisional
expression.

The input is immutable and never adopted or modified. A successful result owns
its new expression. `sourceNodeIndices[j]` maps each output postfix node to its
source node; a folded constant maps to the source operator at the root of the
folded subtree. This lets callers translate an evaluator's `failedNode()` back
to the source position. The result is idempotent under the same policy and
configuration. All operations and tie decisions are deterministic and consume
no RNG state.

## Floating-point contract and portability

The header inherits Genetik's strict native binary64 build contract. Use
`Genetik::Genetik` (which propagates strict floating-point options for
qualified GNU/Clang consumers) or provide equivalent options. Fast-math,
finite-only math, contraction/reassociation, non-default rounding, flush-to-zero
and trapping floating-point modes are unsupported. The API checks
round-to-nearest and probes gradual subnormal preservation before processing.
Portable C++ cannot reliably query whether traps have been enabled; non-trapping
arithmetic is a caller precondition. Do not mix translation units compiled with
incompatible inline floating-point semantics.

The exact policy's mathematical claim is independent of host libm because it
does not fold transcendental functions. The checked policy deliberately uses
the local evaluator and runtime math library. Cross-platform bit-identical
results, exported checked-folded expressions, and equivalence outside the same
qualified execution environment are not promised. The pass can raise
floating-point status flags while evaluating constants; removing an operation
can also change which flags a later evaluation raises. Exception-flag
equivalence is outside both policy contracts. The API does not clear or restore
floating-point exception flags.

## Retained corpus qualification

The ARM64 deterministic-postprocessing investigation at
`investigation/deterministic-postprocessing-arm64-20261231` (commit
`4fbee5b6606e15518e1dd7e2884508eee380c0b2`) contains the 510-expression,
170-dataset synthetic corpus and independent rational audit. It reports 206
exact arithmetic simplifications (5.56% total node reduction) and 402 checked
binary64 simplifications (16.36%). On that panel, every sampled train/test and
stress prediction bit, validity state and failure location matched. Its
whole-equation rational audit found five checked-binary64 counterexamples
across four expressions. These are engineering replay results, not independent
statistical evidence or proof for arbitrary trees. A result on another compiler,
libm or architecture can differ, particularly under `checkedBinary64`.

See [the runnable quickstart](../examples/quickstarts/expression_simplification.cpp)
and the API header for exact result and refusal enumerators.
