# Rational initializer under a fixed work limit

The opt-in rational initializer now forwards the fitter's selected model when a
later family reaches `ResourceLimit`. The batch retains the fitter's original
status and detail, and charges the existing initializer work total. It forwards
only that selected, fully scored model for this stop. Successful completion
keeps its existing ranked successful-model behavior. `InvalidInput` never
forwards a model, even when completed models remain available for inspection.

The public initializer regression covers exhaustion before any completed
model, exhaustion after a model was scored, `InvalidInput` after a stored model,
and rejection when the selected expression is outside the search grammar. The
positive case enters through `symbolicRegression`: a selected rational
expression occupies a reserved initial slot, is scored through ordinary search,
and is eligible for ordinary population selection.

## Deterministic before/after comparison

The synthetic training rows are `(x, 1 + 2*x)` for `x = -1 + 0.2*i`,
`i = 0..10`. Both versions use numerator degree 3, denominator degree 0,
maximum parameters 4, coefficient bound 10, and a 300-unit initializer work
allowance. Search uses seed 41, four initial candidates, one reserved initializer
slot, four candidate evaluations and four training-loss attempts, and an
initialization depth of one. Its grammar is `+`, `*`, `/` with constants 1 and
2. The same public provider and public `symbolicRegression` entry point are
used on base `ef0fe80e51330104c2ddcf710e66340f152bd2fa` and the candidate.

| Version | Initializer status/detail | Initializer work | Offered expression | Search candidates / training losses | Winner | Training MSE |
| --- | --- | ---: | --- | ---: | --- | ---: |
| Base | `resource_limit` / `design operation allowance` | 253 | none | 4 / 4 | `x0` | 1.4 |
| Candidate | `resource_limit` / `design operation allowance` | 253 | `((1.0 + (2.0 * x0)) / 1.0)` | 4 / 4 | `((1.0 + (2.0 * x0)) / 1.0)` | 0 |

The initializer work and stop metadata are identical. The candidate improves
the winner solely because ordinary search can now admit and score the fully
completed fit within its existing reserved slot and budgets. No additional
fitter work is performed; its ordinary candidate score uses the same search
evaluation counted above.
