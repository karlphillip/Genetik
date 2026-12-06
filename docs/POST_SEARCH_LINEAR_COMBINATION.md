# Opt-in post-search linear combinations

`PostSearchLinearCombination.hpp` adds a training-only fit over expressions
already retained by `symbolicRegression()`. It does not change search, variation,
initialization, RNG state, or the ordinary winner. For a useful multi-expression
pool, configure ordinary search with `SelectionStrategy::Pareto`; the post-search
adapter reads only the returned incumbent and final Pareto frontier. It does not
call the search again or refit source terms.

For each retained single term and each bounded unordered pair, the adapter solves
ordinary unweighted least squares for an intercept and one or two coefficients.
It uses the bounded column-pivoted Householder solver already used by the rational
fitter. The generated model is a standard Genetik expression:

```text
intercept + coefficient_1 * term_1 [+ coefficient_2 * term_2]
```

The operator grammar must admit `Add` and `Multiply`; every source-term operator
must also be admitted. Fitted literals must be present in the discrete constant
set or within the configured continuous interval, and always obey the problem's
absolute constant limit. The complete generated tree is validated against the
problem's node, depth, arithmetic and schema limits, then scored again with the
public MSE evaluator. A combined expression replaces the incumbent only when its
training MSE is strictly lower. Exact training ties retain the original winner.
The result exposes both `originalWinner` and the best `bestCombined` expression,
as well as `selectedExpression` and status; a work-limit stop preserves the
incumbent even if a partial combined fit was found.

`maximumCandidatePool` bounds examined archive records (the incumbent followed
by returned Pareto points), `maximumPairsConsidered` bounds two-term fits only;
all eligible one-term fits are attempted before pair enumeration. `maximumRows`
and `maximumWorkspaceBytes` bound solve dimensions and the combined live term
prediction, target, design, and least-squares scratch storage. Workspace sizes
are checked with overflow-safe arithmetic before the corresponding buffers are
allocated. A `Pow` exponent literal may come from `realExponents` in exponent
position; this does not admit it as an ordinary fitted coefficient.
Each candidate is used once per pool, so exact duplicate representations do not
create rank-deficient duplicate columns. `maximumWorkUnits` is shared across
candidate grammar validation, training term evaluations, design preparation,
least-squares work and final public-score evaluations. Evaluation work is
counted from observed row visits and expression arithmetic operations; the
Householder solver counts its actual matrix-cell visits/updates and reductions.
Conservative preflight bounds keep an individual evaluator call within the
allowance. Candidate screening uses only training rows. The optional
`certificationDomain` applies the existing original-divisor certificate to each
term before fitting; its internal interval subdivisions are bounded by that
assessor but are not included in `totalWorkUnits`. Without it, validity is limited
to the checked training evaluations; no whole-domain claim is made.

The supplied-term deterministic contract uses `x` and `x+x²` on five training
points with target `1+2x−3x²`. It obtains intercept 1 and coefficients 5 and −3,
then checks independent held-out predictions. This is a mechanism test with
provided terms, not autonomous discovery. Separate checks cover duplicate terms,
a term with a source-domain hole, invalid training evaluation, and work exhaustion.

The synthetic public-search rehearsal uses one unchanged ordinary search result
as the source pool for both reported equations. The search objective, archive and
the post-search selector all see training rows only; held-out scoring occurs once
after the selected expressions are frozen. The fitter is opt-in and entirely
post-search. It adds no candidate calls to the evolutionary search and does not
alter production defaults.

## Synthetic public-search scorecard

The fixture is `0.3 + 0.6*sin(x) + 0.4*x²`, with 15 evenly spaced training
inputs on `[-π,π]` and 9 shifted, disjoint held-out inputs. Ordinary public
search used seed 42, population 24, two generation attempts, the `+,-,*,sin,powi`
grammar, continuous constants in `[-8,8)`, and Pareto selection to return retained
terms. The post-search arm consumed that exact result once; no search was repeated
and no held-out row entered fitting or selection.

| Output | Equation | Training MSE | Held-out MSE | Nodes |
| --- | --- | ---: | ---: | ---: |
| Ordinary winner | `((x0 - (x0 - 0.17195680426305415)) * (x0 * x0))` | 2.087835649664262 | 1.6939237951360164 | 9 |
| Post-search selection | `((0.3000000000000001 + (2.3261655839340469 * ((x0 - (x0 - 0.17195680426305415)) * (x0 * x0)))) + (0.14643370698154948 * x0))` | 0.087378188696025288 | 0.07124754814475312 | 17 |

The best combination used two retained expressions: `((x0 - (x0 -
0.17195680426305415)) * (x0 * x0))` with coefficient `2.3261655839340469` and
`x0` with coefficient `0.14643370698154948`; the intercept is
`0.3000000000000001`. It improved both training and held-out MSE in this synthetic
screen. Both equations are defined for all real inputs and contain no division.

The pool contained 3 retained expressions. The fitter attempted 3 single-term
and all 3 two-term fits; 3 fits were rank-deficient, no generated model failed
grammar/literal admission, and 3 combined expressions were rescored by the public
training evaluator. It used 135 term-evaluation units, 22 grammar-validation
units, 225 design-preparation units, 2,109 Householder units and 285 public-score
units (2,826 total), with 0.001514 seconds measured process CPU for the
post-search call in this local run. These counters are the feature's declared work
units; elapsed CPU is reported separately.
