# Explicit nonlinear two-term fitting

`<NonlinearPairRegression.hpp>` provides
`fitNonlinearPair(problem, outputOperators, config)` for callers who
explicitly want a bounded sum of two terms from Genetik's experimental
nonlinear dictionary. It is an opt-in standalone fitter. It does not
change `symbolicRegression()`, add an evolutionary fallback, detect an
unknown model family, or establish that a returned expression is the
unique generating equation.

The API uses only the immutable training rows. Its current input contract
is an ordinary base `RegressionProblem`, unweighted MSE, exactly 128
training rows, two or three variables, finite inputs in `[-2, 2]`, finite
targets with magnitude at most `1e8`, expression limits admitting 31 nodes,
depth 8, constants of magnitude 2 and 30 arithmetic operations. A
constant response and a numerically deficient affine design are declined.
The ordinary default expression depth is six and is not sufficient for this
solver; callers must opt into the documented limits. Other problem types,
losses, shapes and ranges return a typed refusal.

The solver searches a fixed finite dictionary. It first screens affine
single terms and selected variable-pair products. If that does not reach its
internal stopping condition, it screens bounded pairs of sine, cosine and
exponential features over variables and pairwise sums, differences or
products, including one inner unary transformation. Feature scales and
coefficient bounds are fixed by the implementation. A centered projection
ranks candidates; a bounded pivoted Householder QR solve verifies a small
shortlist before bounded Levenberg–Marquardt fitting. The selected model is
reconstructed as an ordinary Genetik `Expression` and scored by the normal
binary64 evaluator. No real-arithmetic rewrite is used to bypass expression
semantics.

`outputOperators` is an output filter. It does not alter the internal
feature dictionary or cause another search. If the best selected expression
uses an excluded operator, the API returns `operator_excluded` without an
alternative fit. Variables and constants are always permitted terminals.

## Acceptance and resource contract

One conservative completeness limitation is that the current early-stop rule uses an absolute training MSE threshold (1e-28), while final admission uses the relative residual below. On tiny-scale responses, an early candidate can meet the absolute stop threshold and then fail relative admission; later dictionary stages are not resumed, so this can abstain even if an unvisited stage might have produced a qualifying fit. It cannot turn a failed residual check into acceptance.

The default gate is relative training residual

```text
||prediction - target||_2 / ||target||_2 <= 1e-12
```

computed with iterative `hypot`, separately from the reported public MSE.
A zero threshold requires exact equality on every training row. This avoids
accepting an underflowed squared error as an exact fit. Small-scale targets
can still be declined; constant targets are explicitly declined. For a
large offset response, the relative residual may be small despite an
absolute error that matters to an application. A successful result should
therefore be checked against the caller's scale and use case.

The implementation admits at most 106,358 pair visits for two variables or
599,352 for three variables, 768 features per expanded stage, 12 fitting
starts, 1,536 fitting loss attempts and 32 QR checks. Configuration limits
below the full conservative pair or fitting allowance decline before search;
these values do not raise the implementation's hard ceilings. The reported
counters include pair visits, fitting starts/attempts, QR checks and maximum
feature count. Other deterministic preparation and scoring work is bounded
by the fixed row, feature and expression limits but is not represented as a
single public operation counter.

There is no process-wide or hard byte-allocation guarantee. Peak memory also
includes expression nodes, feature vectors, QR matrices, optimizer state and
allocator overhead. The local Jetson qualification observed about 10.4 MiB
peak RSS on the largest three-variable fixture; that is one host measurement,
not a portable ceiling. Applications requiring a strict memory limit should
run the solver under their own resource supervision.

The optional `ExecutionContext` is borrowed for the synchronous call and must
outlive it. Cancellation is cooperative during feature generation, screening,
fitting and before publication. Partial pair and fitting work is retained in
the returned `cancelled` result. There can be a race if cancellation arrives
at the same instant as successful completion. Unexpected operational errors
propagate; only the existing nested evaluation-cancellation exception is
converted to a typed cancellation result.

The solver checks finite predictions on training rows, training-derived
center and signed-zero probes, and every corner of the observed input box.
These finite probes do not prove validity throughout a continuous domain or
outside the observed box. Successful numerical fit is not a proof of
mathematical identity. The benchmark's interval witness check disproved all
206 accepted returned expressions in its two archived panels, despite many
meeting the strict numerical training/interpolation/extrapolation thresholds.
Mathematical equivalence and exact binary64 execution equivalence are
separate claims.

```cpp
auto fit = fitNonlinearPair(problem, outputOperators);
if (fit.succeeded()) {
    std::cout << fit.expression->toString() << '\n';
} else {
    std::cerr << nonlinearPairFitReasonName(fit.reason) << '\n';
}
```

The runnable example is
[`examples/quickstarts/nonlinear_pair.cpp`](../examples/quickstarts/nonlinear_pair.cpp).
This API is experimental and narrow. It is intended for a caller who has
already chosen this model family, not as a general symbolic-regression
replacement.
