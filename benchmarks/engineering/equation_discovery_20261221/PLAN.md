# Equation-discovery development benchmark

## Scope and frozen development matrix

This synthetic engineering benchmark uses the public `symbolicRegression()` and `fitConstants()` APIs, one process at a time, an optimized strict-FP build, and no production algorithm changes. Matrix: eight equation families × two independent dataset/parameter seeds × two process-CPU caps (3 and 10 seconds) × four arms. It is a mechanism and feasibility screen, not confirmatory statistical evidence.

Each dataset seed independently draws equation coefficients and an input-distribution choice. Training, interpolation, domain-valid extrapolation, and identity-challenge inputs use separate derived seeds. Search and fitting see only training rows. Candidate selection uses training MSE and deterministic expression-size tie-breaking. Assessment vectors are computed only after search and training-based model selection return.

Workloads: linear (2 variables), polynomial (3), rational (2), trigonometric interaction (2), nested composition (3), log/radical (2), exponential product (3), and a five-variable Feynman-shaped rational/nonlinear law (5). Grammar: `+,-,*,/,sin,cos,exp,log,sqrt`; max size 31 nodes/depth 8. Training uses 128 rows except the five-variable workload (256); each assessment split uses 256 rows. Extrapolation expands the sampled coordinate range while remaining inside the target's declared real domain.

The trig-interaction workload also emits a deliberately wrong control with the same sampled coefficients but replacing `sin(c*x0*x1)` by `c*x0*x1`. This row is assessed only after search and is never offered to candidate selection. The archived PR #140 wrong-control result is retained separately in the report.

Search settings are fixed across workloads: population 48, elites 2, fit every generation, maximum 2,000,000 training-loss attempts/evaluations and 100,000 generation attempts. Constant fitting uses bounds `[-2,2]`, initial step `0.5`, minimum step `1e-8`, 4 sweeps, 64 proposals and 64 loss attempts. B/C refinement reserves 1,200 attempts over three structures; each fit has an explicit 400-attempt limit, 128 sweeps and 8,192 proposals. The constructor uses six-node features, pool 320, 96 retained products, beam 4, 100,000,000 work units, 64 MiB workspace, two expression slots, 2,000,000 pair candidates, and 100,000 enumerated features.

Arms:

* A: conventional random initialization and evolution, no final refinement.
* B: same search plus public three-structure final refinement.
* C: two opt-in constructed slots, final refinement, and conventional random initialization in all remaining slots.
* D: constructor output plus ordinary constant fitting, no evolution; choose among fitted outputs by training MSE, then node count and expression text.

All arms use paired search seeds; the initializer has an independent derived seed. CPU includes initialization and final refinement. Evolution is stopped at `budget - 0.8 s` at a publication boundary, leaving a fixed allowance for generation/refinement completion. CPU and elapsed overshoot are reported, not excluded. D is not padded to consume unused CPU.

## Scoring and interpretation

For each candidate record training MSE, interpolation MSE, domain-valid extrapolation MSE and independent identity-challenge MSE. Also report scale-normalized RMSE using training-target RMS. Numerical recovery is joint training/interpolation MSE ≤ `1e-4`, `1e-6`, `1e-8`, and `1e-12`; these are tolerance classifications only. A conservative symbolic disposition is `proved` only for exact parse-tree/constant identity or supported exact algebraic simplification with matching domains; `disproved` requires a finite domain-valid counterexample; all other cases are `unresolved`. Sampled numerical agreement is never proof.

Retain raw provider expressions, the complete raw initial population (marking constructed slots separately), prepared generation-zero expressions after ordinary fitting, each committed generation's best, and the final returned model after optional refinement. Saved expressions are assessed only after each search exits.
