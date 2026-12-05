# Accuracy-constrained symbolic model selection

`selectAccuracyConstrainedModels` is an opt-in post-search selector for scalar
mean-squared-error searches. It returns the search incumbent as
`lowestTrainingLoss` and, when one exists, the smallest domain-certified model
whose training RMSE divided by `max(1, training-target RMS)` is at most the
caller’s tolerance. A missing strict result is reported by
`qualifierFound == false` and `outcome`; the lowest-loss model remains
available.

Selection consumes the already-scored incumbent and returned Pareto candidates
from `SymbolicRegressionResult`, or a caller-provided span of
`ScoredSymbolicModel` records carrying scores computed earlier. It performs no
search, fit, or candidate prediction. Among eligible models it minimizes
physical `Expression::nodeCount()`, then training MSE, then canonical
`Expression::toString()` text. The training score and tolerance are the only
selection criteria; held-out data is not accepted by this API.

For `SymbolicRegressionResult`, every cached candidate must originate from an
MSE problem with the same training rows as the supplied problem; Pareto cached
loss must also agree with the candidate fitness. An MAE score or a score from
different training observations is rejected instead of being treated as MSE.
The explicit pre-scored span overload remains caller-controlled and treats its
provided scores as MSE. Target RMS uses a scaled sum-of-squares calculation,
and qualification compares mantissa/exponent forms so an underflowed displayed
normalized error cannot qualify a positive-MSE model at zero tolerance. The
comparison uses the inclusive squared inequality
`n * MSE <= tolerance^2 * max(n, sum(target_i^2))` with scaled mantissa/exponent
arithmetic, so intermediate squares and products do not overflow or underflow.
It adds no blanket epsilon.

The strict domain check examines each original `Divide` node’s right-hand
subtree before any algebraic rewriting. It certifies a divisor only when an
outward-rounded interval enclosure over the supplied finite box is strictly
positive or strictly negative. The denominator enclosure supports variables,
binary64 constants, `+`, `-`, `*`, `/`, `sin`, `cos`, and nonnegative `powi`
through exponent 8. `sin` and `cos` use the conservative enclosure `[-1,1]`.
A nested division is evaluated only after its own original divisor has a
strict sign enclosure. `exp` and any other unsupported operator inside a
divisor are left uncertified. At the full-expression level the
supported total operators are variables, constants, `+`, `-`, `*`, `/`,
`sin`, `cos`, `exp`, and nonnegative `powi` through exponent 8. Other operators
are conservatively excluded from the strict result. This API certifies the
explicit division domain; callers needing certificates for additional
operator-specific restrictions should use an assessor designed for those
operators.

Native expression literals are the binary64 values stored by `ExpressionNode`,
not exact decimal rationals from source text. The assessor performs no
simplification, so a removable hole such as `(x0*x0-1)/(x0-1)` remains excluded
on `[-1,1]` because its original denominator reaches zero.

See [`examples/quickstarts/accuracy_constrained_selection.cpp`](../examples/quickstarts/accuracy_constrained_selection.cpp)
for a `find_package(Genetik)` installed-consumer example.

## Archived #104 replay

The public selector was replayed on the eight saved #104 candidate sets (160
already-scored candidates total), with their saved training MSE values and
frozen training CSVs. No search, fitting, or candidate rescoring was performed.
All 160 division-domain statuses matched the additive v3 assessment. The
lowest-loss choice matched in 8/8 sets, and the 0.01 and 1e-6 selections
matched in 8/8 each (24/24 selector rows). The selector also retained all eight
empty/nonempty strict-result decisions.

The native API sees `Expression` nodes after decimal text has been converted to
binary64. The v3 retrospective assessor operated on saved equation text and
its own source-literal model. Those representations can differ for decimal
spellings that round to the same binary64 value. No domain-status difference
occurred among these 160 archived candidates; the public result is based on
the C++ expression and its stored binary64 literals.
