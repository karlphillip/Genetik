# Explicit quadratic polynomial fitting

`<QuadraticPolynomialRegression.hpp>` provides
`fitQuadraticPolynomial(problem, grammar, config)` for callers who already
know that they want a nonconstant polynomial model of degree at most two.
It fits every linear and pairwise degree-two monomial, selects a deterministic
compact support from training data, refits that support, and returns an owned,
checked `Expression` only when the configured normalized training residual
passes. It is an explicit family-specific fitter: it does not detect the
family automatically, invoke evolution, or prove that the generating equation
was quadratic.

The API reads only the immutable training rows in an ordinary base
`RegressionProblem` with unweighted MSE. It declines other objectives and
derived problem types because their scoring semantics can differ. The full
candidate support is `1`, each input variable, and every unordered degree-two
product including squares. The first bounded solve uses scaled columns and
deterministic pivoted Householder QR. Terms are retained by the magnitude of
their fitted coefficient times their training RMS, with monomial order breaking
exact ties. The materialized support is then refit with a second bounded QR
solve. All returned arithmetic is ordinary Genetik `Add` and `Multiply`;
strict binary64 evaluation remains authoritative. No algebraic reassociation or
coefficient nudging is applied.

## Limits and result handling

The hard envelope is 10,000 rows, 8 variables, 64 MiB estimated workspace,
and 100,000,000 work units. The full degree-two basis has at most 45 columns.
`QuadraticPolynomialFitConfig` can lower each row, dimension, workspace, and
work ceiling. Values above the hard ceilings are capped. A checked conservative
workspace preflight covers the simultaneous design/QR matrices, row storage,
fit vectors, feature descriptors, expression scratch, allocator slack, and
scoring workspace. The work preflight bounds both QR solves and the other
charged stages before allocating the design matrix.

`workUnits` includes the response scan, feature construction and scaling,
feature ranking, support construction, coefficient placeholder replacement,
refit-basis evaluation, both QR solvers, public-problem scoring, and a
separate pass for the normalized residual. Each of the two final passes
is charged one work unit per expression node per training row.
QR operations are charged by the shared Householder routine. The other stages
use conservative, deterministic operation bounds. `estimatedWorkUnits` is the
preflight upper bound; it may exceed the final `workUnits` when support pruning
reduces the second solve or materialization work. The scoring row and
arithmetic counters report only the `RegressionProblem::measureWithWork`
pass.

The default acceptance rule is

```text
training SSE / centered training-target sum of squares <= 1e-12
```

and the minimum observed QR diagonal ratio defaults to `1e-10`. The residual
pass evaluates the checked expression in binary64, then scales the residuals
and targets by a common power of two before computing the ratio. This
preserves relative errors when the public MSE rounds to zero for tiny
responses. A zero residual threshold requires every prediction to equal its
training target. Both thresholds are configurable.

Constant responses (including all-zero responses), rank-deficient designs,
ill-conditioned fits, coefficients
outside `RegressionProblem::limits().maxAbsConstant`, grammar/size failures,
and resource limits return stable typed reasons. Allocation failures and
unexpected operational exceptions propagate. A small or numerically
ill-conditioned design may decline even when a polynomial fit appears
plausible. Noisy or nonquadratic data can either decline or pass the strict
training residual gate by approximation; callers must not treat a successful
fit as proof of the generating family or exact mathematical identity.

```cpp
auto result = fitQuadraticPolynomial(problem, grammar);
if (result.succeeded()) {
    const Expression& model = *result.expression;
    const auto mse = problem.measure(model).loss.score();
} else {
    std::cerr << quadraticPolynomialFitReasonName(result.reason) << '\n';
}
```

The complete runnable example is
[`examples/quickstarts/quadratic_polynomial.cpp`](../examples/quickstarts/quadratic_polynomial.cpp).
The API does not change `symbolicRegression()`, initialization, fitting
defaults, genetic operators, checkpoint identity, dependencies, or the
ordinary search path.

## Scope of the retained qualification evidence

The previous audit has a material dataset-count discrepancy. Its pilot and
final tables contain 240 scheduled case entries each, but the tables share 80
challenge identities. Across both there are 400 distinct recorded identities,
not 480 independent datasets: 320 distinct positive cases and 80 challenge
cases. The two positive sets are distinct; the challenge set is repeated. The
revised plan's challenge seed base also differs from the seed formula in the
generator and retained rows. The archived records and their hashes remain
unchanged. The final process receipt describes one qualification process, not
all historical work. Therefore the retained evidence does not establish that
all proposed cases were fresh independent confirmation or provide cumulative
CPU accounting for the full investigation.

The read-only recount was reproduced from investigation commit
`d182f00a4058baf7d12f4d83d202ae3929a4dc67`; its original audit commands and
records are retained in the
[quadratic coefficient audit](https://github.com/karlphillip/Genetik/tree/d182f00a4058baf7d12f4d83d202ae3929a4dc67/benchmarks/engineering/quadratic_coefficient_audit_20261223).
This production API adds no datasets or timing claims. Its tests use fixed
literal fixtures only. The archived table does not retain the full training
rows needed for a fresh row-for-row differential run of all 160 successful
positive cases. The implementation uses the same factor-off two-solve fitter
and deterministic support rule as the retained F method, and the published
two-variable example is reused as a fixed contract fixture; that is not a
substitute for the unavailable full output comparison.
