# Which nonlinear structures reached the returned equation?

Read-only audit of the [equation discovery diagnostic](../equation_discovery_20261221/REPORT.md) on Genetik main at `28e9be6b5f930e6ea876e6fa4800df934cc769fb`. The inputs predate PR #143. This replay uses only committed records. It runs no searches, fits, generators or solvers.

## Findings

The archived study has two datasets per family, each reused across two budgets (3 and 10 CPU seconds) and three search configurations (A ordinary, B with final refinement, C with refinement and constructive initialization). The 12 observations per family are correlated. We exclude D, the constructor-only diagnostic. Of eight families, five have at least one of sin, cos, log, exp or sqrt in the reference expression.

| Family | Reference calls and input variables | Final trees containing each call in order | All calls in one final tree | At least two jointly affine slots | Train and interpolation MSE ≤ 1e-4 |
|---|---|---:|---:|---:|---:|
| Trig interaction | sin(x0,x1) | 0 | 0 | 12 | 12 |
| Nested | sin(x0,x1,x2), cos(x0,x2) | 5, 6 | 0 | 5 | 0 |
| Log/radical | log(x0), sqrt(x1) | 0, 6 | 0 | 8 | 3 |
| Exp/product | exp(x0,x1), sin(x2) | 0, 0 | 0 | 9 | 8 |
| Feynman-shaped | sqrt(x2,x3,x4) | 0 | 0 | 9 | 6 |
| **Total across 60 returned expressions** | | | **0** | **43** | **29** |

Here `sin(x0,x1)` means a unary sine whose argument mentions both variables anywhere. Extra variables are allowed. The test ignores coefficient values, operand order, cancellations and the detailed shape of the argument. For example, both sin(x0+x1) and sin(x0*x1) pass. This is a deliberately permissive test of resemblance to the recorded reference syntax. Equivalent expressions can use other operators or identities. Only the archived disjoint interval witnesses establish disagreement under the prior checker's interpretation. All 96 A/B/C results have such witnesses, including the 29 loose numerical successes above. The replay checks the stored interval endpoints and run IDs without recomputing enclosures.

The clearest distinction is between trig interaction and log/radical. For trig interaction we saw no matching sine in any finite-training-score initial expression, recorded best-so-far snapshot, or returned tree. For log/radical all 12 prepared populations contained both calls across members, yet no prepared member contained both. No recorded best-so-far snapshot combined them either. The archive lacks most later population members and rejected proposals. It cannot locate the point at which the search lost an ingredient or establish that a specific operator never generated one. These findings do not transfer automatically to newer initializer configurations.

## Why this matters for fitting

A conservative traversal of a fixed expression counts distinct constant occurrences that can be jointly varied affinely in real arithmetic. Each literal contributes one slot. Addition and subtraction combine the child sets. Multiplication keeps the larger set and freezes the other factor. Division freezes the denominator. Unary nonlinear calls freeze all coefficients within the call. Repeated literals are separate occurrences. This count can include redundant or inactive directions, and says nothing about rank, conditioning, domain safety or binary64 equivalence.

The count suggests scope for better coefficient estimation. Changing only constant values cannot introduce the absent calls. Before changing the fitter, measure whether the missing structures were ever proposed, reached the population, or were present only outside the leaders. The existing [grid partitioner](../../../docs/AUTOMATIC_SEPARABLE_REGRESSION.md) and [post-search combination fitter](../../../docs/POST_SEARCH_LINEAR_COMBINATION.md) address different problems.

## Reproduce from repository root

```sh
d=benchmarks/engineering/nonlinear_structure_audit_20261224
python3 -B "$d/audit.py" | diff -u "$d/audit.txt" -
```

The standard-library replay verifies three input hashes, rebuilds postfix keys from the printed expressions, checks each final tree against its run, and tests deliberately incorrect controls. It checks 15,441 stage rows across the 96 search runs. Component hits count runs with a match anywhere in that stage. Pooled hits require every signature somewhere within that run and stage. Same-tree hits require all signatures on one expression. All stage counts require finite training MSE. The separate [Jetson handoff](JETSON_TASK.md) proposes a diagnostic only.
