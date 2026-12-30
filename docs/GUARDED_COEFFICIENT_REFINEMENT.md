# Guarded coefficient refinement

Use `refineCoefficientsWithGuard` on a small, already fitted expression when
you have noiseless binary64 observations. It searches a local neighborhood of
the fitted literals for exact training predictions. It may also remove tiny terms
and regroup three-factor products. The result can decline even a very accurate
model. This function runs only when invoked directly. It does not participate in
`symbolicRegression()`, `fitNonlinearPair()` or [fraction and hundredth
reconstruction](COEFFICIENT_RECONSTRUCTION.md).

## Calling the API

See the [complete quickstart](../examples/quickstarts/guarded_coefficient_refinement.cpp).
The example below assumes `training`, `incumbent` and `grammar` already exist.

```cpp
#include <GuardedCoefficientRefinement.hpp>

GuardedCoefficientRefinementConfig cfg{grammar};
cfg.maxRowEvaluations = 100'000;
const auto fit = refineCoefficientsWithGuard(training, incumbent, cfg);
const auto* proposed = fit.replacementExpression();
const Expression& chosen = proposed ? *proposed : incumbent;
```

The caller keeps ownership of its unchanged expression. The result owns a
replacement only on `refined`. A pointer returned by the accessor borrows that
result and is unavailable on temporaries. Copy the expression if you need it
beyond the result's lifetime. Keep the configuration's grammar and optional
cancellation context alive and unchanged through the synchronous call.
Independent calls use private workspaces. There is no random state.

## Supported inputs

- An ordinary `RegressionProblem` with unweighted MSE and exactly 128 finite
  training rows. Each row has three inputs in [−1, 1]. Assessment rows and
  alternative objectives play no part.
- At most 31 nodes, depth eight and one to six finite literal occurrences
  with magnitude at most two. The training problem's expression limits also
  apply to the supplied and returned expressions. Built-ins are restricted to
  addition, subtraction, multiplication, sine, cosine and exponential.
  Every used operator must be in the supplied, valid grammar. Discrete grammar
  constants initialize search and do not constrain fitted literals to a grid.
- Up to 32 grammar operator entries, 256 terminal constants, 16 positive and
  16 negative exponent entries each and 256 real exponents. Custom descriptors
  are unsupported. The ordinary grammar validator can impose tighter limits.
- Use binary64 with round-to-nearest, gradual underflow, strict FP and
  contraction disabled. The implementation uses explicit `std::fma` in its
  internal two-component arithmetic. No cross-platform libm guarantee applies.

## Decision procedure

1. Replay the incumbent natively. If all 128 target bit patterns match, keep it,
   including the original grouping and signed zeros.
2. Treat literal magnitudes below 1e-8 as zero for proposal construction.
   Drop affected products and additive branches. Refuse unsupported reductions
   such as removing an argument under a unary operator. Try the original reduced
   layout first, then alternative inner pairs for three-factor products.
   Larger product groups can be refused. At most 27 layouts are retained.
3. Fit magnitudes with fixed signs. The independent pass treats occurrences
   separately. A second pass runs if any magnitude is within 1e-7 of the first
   member of an existing group. That pass fits one shared magnitude per group.
   Each pass takes three Gauss–Newton steps with a small two-component
   Householder QR solve. Derivative evaluation requires unary argument high
   components within [−4, 4], finite squared pivots above 1e-36, and updated
   magnitudes strictly between zero and two.
4. For each fitted magnitude try its rounded center and its two neighbors on
   each side. Compare the binary64 output bits, including the zero sign, to
   the targets. Reject multiple distinct matching literal vectors. Multiple
   layouts for the same vector use the first matching layout.
5. Materialize the candidate under the caller's limits. Replay all 128 rows
   through `Expression::evaluate`. Require finite values at all 27 combinations
   of input minima, midpoints and maxima. Repeated coordinates still count.
6. Move each literal occurrence one representable step in each direction,
   independently, in the chosen layout. Any identical training output vector
   vetoes the replacement. This check uses the fixed magnitude-two envelope,
   even when the caller's tighter bound would exclude a neighbor.

**Interpretation.** Passing detects agreement on the supplied samples. Other
expressions, simultaneous changes to several constants and more distant
neighbors may reproduce every bit. The check cannot establish a unique
generating equation, mathematical identity, global domain safety or improved
generalization. A veto can preserve an incorrect incumbent or discard a correct
proposal. Noise, rounding conventions and algebraic regrouping can prevent a match.

## Limits and failure behavior

`work.evaluations()` sums attempted row evaluations, including the incumbent,
Jacobian rows, both scans, winner validation, probes and neighbor checks.
Each row is charged before evaluation. A derivative row counts once regardless
of the number of columns. A comparison can stop at its first differing row.
Candidate and neighbor trial counters count entries into a comparison even
when its first row is denied. These counts do not measure FLOPs, time or bytes.

| Setting | Default and maximum |
| --- | ---: |
| `maxRowEvaluations` | 10,002,587 |
| `maxScanRowsPerMode` | 5,000,000 |
| `maxGuardRows` | 1,536 |

The total includes at most eight 128-row passes outside the comparisons
and probes. Zero permits no rows of the corresponding kind. Structural
validation, bounded layout enumeration, QR solves and materialization are
separate from row accounting. The system has six columns at most. Only
the first matching vector and an ambiguity flag are needed during scanning.
Standard container and expression allocations have no hard byte or RSS cap.
Allocation failures and unexpected operational exceptions propagate.

`ExecutionContext::requestStop()` is polled on entry, before every charged
row, between stages and before returning a refined candidate. A bounded
operation such as a QR solve can finish before the stop is seen. A cancellation
race after the final check may still return a completed result. No partial
proposal is published. Use `guardedCoefficientRefinementReasonName` for logging.

| Reason | Meaning |
| --- | --- |
| `refined` | A replacement passed all checks. |
| `alreadyMatched` | The supplied expression reproduced every training bit. |
| `noMatch` | No scanned candidate reproduced every bit. |
| `ambiguous` | Distinct literal vectors matched. |
| `neighborCollision` | A one-step neighbor also matched. |
| `unsupported` | Problem, grammar envelope, expression, reduction or resulting shape is outside scope. |
| `invalidConfig` | A cap exceeds its maximum or grammar validation failed. |
| `numericalFailure` | Evaluation, QR, a parameter update, validation or a probe failed. |
| `budget` | A required row or layout exceeded the configured or built-in limit. |
| `cancelled` | A cooperative stop was observed. |

The guarded policy follows the [native prototype](https://github.com/karlphillip/Genetik/commit/660d10cf9b0ae5ae13bdf96be51a497364f29597).
The public API adds caller limits, grammar validation, native incumbent
evaluation and the 27 finite probes. Only the accepted expression is exposed.
