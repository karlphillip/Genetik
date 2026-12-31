# Prospective Phase 3A pilot protocol (not executed)

## Purpose and frozen scope

Measure whether existing independently callable solvers add complementary
equation recovery under a common process-tree CPU budget, then whether routing
from training-only diagnostics improves on a simple fixed order. This protocol
is a proposal, not authorization or results. It starts with 24 clean datasets:
four independently generated datasets in each of six three-variable families.
Each has 128 training rows, variables in `[-1,1]`, common unweighted MSE, and
the shared grammar `Add, Subtract, Multiply, Divide, Sin, Cos, Exp` under model
limits `{31 nodes, 8 depth, |constant|<=2}`. Coefficients and input/sample
seeds are independent and recorded. Assessment generation is separate.

The six family strata are: degree-two polynomial; a nonlinear pair such as
`a*cos(b*x0*x1)+c*sin(d*x2)`; a supported nonlinear composition such as
`a*sin(b*cos(c*x0+d*x1))+e*exp(f*x2)`; a three-variable exponential argument;
a trigonometric product; and a mixed structure selected to be outside the
current pair/composition dictionaries. Every coefficient is prospectively
bounded below magnitude 1, so the generated constants are within the shared
constant interval. Before any search, a deterministic expression validator
must confirm the target grammar, depth, node and constant limits. The last
three structures are transfer challenges, not presumed solver-supported.

Freeze these exact structures before generating coefficients:

1. `c0+c1*x0+c2*x1+c3*x2*x2+c4*x0*x1+c5*x1*x2` (27 nodes at the listed
   postfix construction, degree at most two).
2. `a*cos(b*x0*x1)+c*sin(d*x2)`.
3. `a*sin(b*cos(c*x0+d*x1))+e*exp(f*x2)`.
4. `a*exp(b*x0+c*x1+d*x2)` (all three variables occur in the exponential
   argument).
5. `a*sin(b*x0*x1)*cos(c*x2)`.
6. `a*sin(b*x0+c*x1)*exp(d*x2)+e*x0*x2` (nonlinear product plus a distinct
   polynomial interaction).

Draw each magnitude independently from a fixed, published finite list such as
`{0.25, 0.4, 0.6, 0.8}` and draw signs from independent coefficient seeds.
Do not postselect a coefficient set using solver outcomes. The generator must
serialize each target to an `Expression` and reject the *schedule design*
before execution if any target violates the common grammar/limits; never
silently replace a difficult scheduled case after seeing solver output.

For each dataset, training uses a fixed seeded Latin-hypercube draw. Two
independent evolutionary seeds are nested within each dataset. A separate
interpolation set is sampled in `[-1,1]^3`; a domain-valid extrapolation set
is sampled from `[-1.25,1.25]^3` only after a target-domain check. All candidates,
routing decisions, fitting and final selection receive training rows only.
The evaluator/scorer receives the held-out rows only after a policy result is
locked. No noisy cases are in this pilot.

## Arms

All arms have one CPU core and a six-second **total process-tree CPU** ceiling
per dataset/seed; compilation and fixed input preparation are separately
reported, while all runtime screening, native refusal, candidate scoring,
refitting, export and final training-only selection are charged.

* **A — ordinary evolution:** the complete six seconds are available to the
  ordinary `symbolicRegression()` configuration.
* **B1 — fixed reserved portfolio:** predeclare metadata-only eligibility;
  allocate half the budget to equal fixed reservations among eligible
  specialists and half to evolution. Unused specialist reservations stay
  unused. This tests solver availability without budget recycling.
* **B2 — fixed-order recycle:** use the same specialist set and per-call
  controls in a frozen order, then send unused budget to the next listed
  specialist and finally evolution. There is no data-dependent reordering.
* **C — evidence-driven recycle:** same total budget, solver set, and final
  selection as B2. A deterministic, training-only screen (constant/linear and
  quadratic rank/residual, input support, separability only on a complete grid,
  and finite candidate residual shape) chooses the next eligible solver and
  whether to continue. Fixed thresholds are selected on development fixtures
  and frozen before confirmation.
* **D — retrospective oracle (analysis only):** no process call. Once A/B/C
  outputs are frozen, show (i) best held-out candidate and (ii) best candidate
  with independently proved identity. D cannot route, fit, score, or tune a
  live candidate.

Each arm's candidate winner is chosen by one independent common training
rescore: finite predictions first, then training MSE ascending, node count
ascending, and faithful expression text lexicographically. Native admissions
are retained as provided; the common rescore does not relax a solver's own
acceptance gate. If practical, a later comparison may include one predeclared
common admissibility gate, but it must be reported separately and applied to
every arm.

## Analysis

For each applicable solver pair, present the 2x2 both/only/neither table, union,
each solver's unique contribution, refusals, invalid outputs, timeouts and
marginal total CPU. Also report the best individual solver, B1/B2/C's
training-selected winner, the held-out retrospective oracle, the identity
oracle, and cases where no output meets recovery. Identity is `proved`,
`disproved`, or `unresolved` from a conservative independent checker; sampled
numerical agreement alone is never called identity.

The archived strict criterion is retained where applicable: MSE `<=1e-24` on
training/interpolation/domain-valid extrapolation plus finite axis and joint
corner probes. Report `1e-12` and `1e-8` numerical tiers and scale-normalized
RMSE as secondary measures. Report held-out and out-of-domain-invalid behavior
separately. Include nodes/depth, candidate and refusal rates, CPU/hit,
distribution and per-dataset seed consistency.

The dataset is the primary sampling unit. Aggregate two search seeds within a
dataset before paired comparisons; use a paired cluster bootstrap over datasets
and exact paired tests on dataset-level binary outcomes. Adjust the planned
primary A-vs-B2, A-vs-C, and B2-vs-C tests with Holm. The 24-case screen is a
feasibility/pipeline pilot only and cannot claim significance or efficacy.

## Fairness and accounting

Run serially with balanced/cyclic arm order on the same host, strict-FP build,
CPU affinity, input bytes, grammar, training objective, runner and supervisor.
Use the existing bounded-process/research execution facilities (including
`scripts/bounded_process.py` where suitable) rather than creating a new
permanent supervisor. The outer supervisor charges process-tree CPU, including descendants. Track
wall time separately; do not compare a native work unit from one solver with a
work unit from another. Preserve each native counter in its own named field.
Record setup, dispatch, conversion, screen, fit, reconstruction, common rescore,
selection and fallback elapsed/CPU where observable. Record actual CPU,
unused allowance and supervisor overshoot. Each arm keeps the six-second
aggregate cap; no arm receives extra budget when a solver refuses.

Specialist APIs have heterogeneous row/dimension contracts. A separate
expanded protocol must define matched strata rather than encode eligibility as
a failure: univariate rational (one variable); multivariate rational (two
variables); automatic separability (two-variable complete rectangular grid);
and the three-variable primary panel. The separability grid is its own
sampling-mode stratum. Do not mix their counts into the 24-case three-variable
primary comparison.

## Prospective decision gates

Proceed to a larger confirmation only if the pilot adapters are reproducible,
all identities and resource records bind, specialist outputs add distinct
strict recoveries on at least two eligible families, and the total cost can be
kept within equal process CPU. The pilot itself does not pass production gates.

For confirmation, preregister a minimum of 20 independent datasets per family
and at least two stochastic seeds per dataset. Require the adaptive C arm to
beat A and B2 on dataset-level strict recovery with multiplicity-adjusted
support, and improve hit-per-process-CPU on more than one eligible family.
Require no material family guardrail regression (predeclare a loss tolerance,
recommended at most 2/20 datasets), no increase in domain-invalid outputs,
and no meaningful complexity inflation (recommend median at most +2 nodes,
while publishing the full distribution). Evidence of benefit only on exact
specialist templates supports narrow dispatch, not a general auto-selector.

Stop or reconsider if C does not beat fixed-order recycling, if screening and
dispatch overhead erase recovery-per-CPU gains, if routing depends on assessment
values, if held-out identity evidence is inconsistent, or if noise/rank
deficiency/domain failures make routing unstable. If only B1/B2 helps, use an
explicit user-selected portfolio. If neither adds value, retain explicit
specialists and direct effort to higher-order structural discovery or
coefficient identification based on the observed residual classes.
