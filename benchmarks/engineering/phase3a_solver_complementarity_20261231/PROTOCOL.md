# Prospective Phase 3A solver-complementarity pilot (not executed)

## Question and scope

Phase 3A asks only which currently available solvers can independently recover
which equations, and whether their returned candidates are complementary. It
has no live routing, portfolio scheduling, reservation recycling, or adaptive
solver choice. Those are a separate future Phase 3B question and are not part
of this protocol. The 24-dataset screen is a feasibility pilot, not a powered
claim of efficacy or statistical significance.

The proposed primary panel has 24 clean, independently generated datasets:
four per family. Every dataset has three variables, 128 training rows sampled
inside `[-1,1]^3`, unweighted MSE, one common grammar, and common expression
limits `{31 nodes, 8 depth, |literal| <= 2}`. The grammar is `Add, Subtract,
Multiply, Divide, Sin, Cos, Exp`; it has no protected operators. Before any
future target invocation, an independently reviewed protocol revision must
freeze the coefficient/input seeds, exact target serialization, and training
row bytes/digests. The proposed coefficient generator samples magnitudes
independently from `{0.25, 0.4, 0.6, 0.8}` with independent signs. No
coefficient, seed, or target may be replaced based on solver outcomes. A
preflight generator must construct and validate each exact target `Expression`
against the common grammar, node/depth/constant limits before execution is
admitted. No dataset or coefficient seed is frozen or generated in this
engineering correction.

The proposed target families are:

1. Quadratic polynomial: `a*x0*x0 + b*x0*x1 + c*x2 + d`.
2. Nonlinear pair: `a*sin(b*x0*x1) + c*exp(d*x2)`.
3. Supported nonlinear composition: `a*sin(b*x0 + c*x1) + d*exp(e*x2)`.
4. Historical three-variable exponential argument:
   `a*exp(b*(x0*x1 + x2)) + c*cos(d*x0)`.
5. Historical trigonometric product plus a linear term:
   `a*sin(b*x0)*cos(c*x1) + d*x2`.
6. Unfamiliar higher-order transfer structure:
   `a*sin(b*x0*x1*x2) + c*exp(d*x0)`.

The first five are intended to lie in the relevant existing specialist family
or current composition dictionary; the sixth is deliberately outside the
current pair/composition feature dictionaries. This is a structural support
hypothesis, not a guaranteed native admission. All six structures use only
listed grammar operators and constants inside the literal bound. Their exact
fully parenthesized operation order is generated as an `Expression` and
validated; do not infer binary64 tree representability from algebraic
notation alone. Prospective dataset generation must fail before solver
execution if any instantiated tree is not representable within the shared
limits.

Training observations are the only data passed to candidate generation,
fitting, native admission, common rescoring, or winner selection. Separate
interpolation and domain-valid extrapolation artifacts are sealed from those
steps and are first opened by the later assessment stage after candidate and
training-selection records are locked. The target generator is not linked into
the adapter executable. No historical assessment observations are reused.

## Independent target invocations

Run every scheduled solver independently on each of the 24 datasets:

- Quadratic polynomial fitter: 24 calls.
- Nonlinear pair fitter: 24 calls.
- Nonlinear composition fitter: 24 calls.
- Ordinary evolutionary symbolic regression: two independent seeds per
  dataset, 48 calls.

Total: **120 target invocations**. There is no rational or separable solver in
this three-variable primary panel: their input-shape contracts differ. A later
matched-dimension stratum may separately cover univariate rational (1D),
multivariate rational (2D), and automatic separability (2D complete rectangular
grid), without counting those eligibility differences as primary failures.

Each specialist call is classified eligible/ineligible before invocation;
eligible calls preserve native refusal/admission semantics. Evolutionary runs
retain their native stopping reason and candidate-present status; candidate
presence is not an admission or recovery claim. Every returned expression is
independently parsed from faithful serialization, checked against limits, and
rescored over the exact training rows with the common strict evaluator.
Numerical recovery, mathematical identity, identity-disproved, identity
unresolved, invalid-domain output, native refusal, unsupported eligibility,
resource refusal, cancellation, timeout, infrastructure error, missing output,
malformed output, failed common rescore, and failed round-trip are separate
outcomes.

The evolutionary comparator must not inherit the production default of
disabled fitting. If this proposal is accepted in a future separately reviewed
protocol, predeclare the following bounded training-only configuration before
generating its panel:

- Population 32; at most 80 generation attempts; at most 2,048 candidate
  evaluations; at most 2,000 training-loss attempts.
- Shared grammar and expression limits above; crossover rate 0.9 and mutation
  rate 0.35; one explicit seed per run; one CPU core.
- Coordinate constant fitting every fourth committed generation, including
  generation zero when scheduled. Fitting constants are constrained to
  `[-2,2]`, matching the expression literal interval. Per fit: at most 24 loss
  attempts, 4 sweeps, and 256 proposals.
- Final refinement disabled, so the comparator has one bounded, auditable
  fitting policy rather than an uncharged second fitting stage.
- Stop at the first native stop condition or supervisor limit. Cancellation,
  timeout, resource refusal, and no candidate remain distinct outcomes.

This is a proposed pilot policy, not a production-default change. The
engineering-only calibration in this correction used fixed, already-existing
synthetic fixtures and showed the fitting-enabled run normally returns well
inside six process-CPU seconds on this host. That calibration chose only a
resource-feasible config and did not inspect any scientific-panel outcomes.
If the policy is later adopted, do not silently shrink or retune it after
prospective panel generation; a material change requires a new reviewed
protocol revision.

## Independent measurements and analysis

For each applicable solver pair, report dataset-level both/only-A/only-B/neither,
union, unique contributions, leave-one-solver-out recovery, native refusals,
invalid outputs, timeouts, and marginal process-tree CPU. Report each
individual evolutionary seed and the predeclared best-of-two result separately;
the two seeds are nested repetitions, not independent datasets. Do not compare
a best-of-two total cost to one deterministic call as if budgets were equal.

Report separately:

- Native status/admission and candidate returned.
- Common checked training MSE and strict numerical recovery.
- Held-out interpolation/extrapolation error and invalid prediction counts,
  evaluated only after selection is locked.
- Independently proved, disproved, or unresolved mathematical identity.
- Training-selected winner under finite prediction, MSE, node count, then
  faithful text ordering.
- Retrospective best held-out candidate and retrospective best independently
  proved identity, both computed only after all live outputs are frozen.
- Cases where no solver generated a qualifying candidate.

The held-out and identity oracles are offline diagnostics. They may not route,
fit, choose a candidate, alter thresholds, or tune a config. Numerical
agreement is not proof of identity. Retain the strict numerical criterion
`MSE <= 1e-24` on training, interpolation, and domain-valid extrapolation plus
finite axis/joint-corner probes; report the `1e-12` and `1e-8` tiers and
scale-normalized RMSE secondarily. Keep real-function identity separate from
binary64 execution equality.

The dataset is the sampling unit. Show both individual seed outcomes and
best-of-two outcomes. For inferential comparisons, first aggregate nested seed
results per dataset by the frozen rule, then use dataset-level paired tests and
a paired bootstrap over datasets. Four datasets per family are only pipeline
and feasibility evidence, not significance evidence.

## Resource and data isolation

Use the existing `scripts/bounded_process.py` supervisor and existing research
artifact/receipt verification path; do not add a new permanent supervisor.
Pin one available CPU with `taskset -c` and verify the target's inherited
`effective_cpu_affinity`. The resource reservations for the target stage are
120 calls * 6 CPU seconds = **720 target process-tree CPU seconds**. With the
current default 3 CPU-second isolated-supervisor allowance, reserve at least
another **360 supervisor CPU seconds**, so the minimum search-stage CPU
reservation is **1,080 seconds**, before runner coordination, compilation,
preflight, verification, scoring, aggregation, or retries (scheduled retries
are not allowed in this pilot). At a 15-second per-target wall cap plus three
seconds of supervisor allowance, the simple per-call reservation sums to
2,160 elapsed seconds, before the other stages. Freeze actual per-call wall
limits and include all stage/outer reservations in a reconciled plan; do not
activate a plan that does not fit.

`RLIMIT_AS` is a hard per-process address-space limit inherited by descendants;
512 MiB is the proposed cap for each target process. The supervisor's sampled
process-group RSS is an observed aggregate, not a hard aggregate memory limit.
Report target process-tree CPU, supervisor CPU lower bound, elapsed/wall time,
peak sampled process-group RSS, address-space configuration, status, and
observed overshoot separately. A native work unit is not interchangeable with
another solver's counter or CPU seconds. Keep each API's named native counters.

The adapter receives only staged training bytes on stdin. The existing
campaign runner receipt must bind the actual stdin-byte digest, exact
command/configuration, output digest, process status and resources. A
separate ledger-backed verifier checks those against the frozen manifest and
adapter record. Assessment artifacts must not be in the
execution-stage manifest, argv, environment, cwd, or any dependency available
to fitting/selection; the later assessment stage gets them only after a locked
candidate record. Missing or stale receipts, wrong dataset/run IDs, mismatched
configuration hashes, output hash mismatch, and input digest mismatch reject
the stage as evidence-integrity failure, never as mathematical failure.

## Phase 3B (separate future proposal, not part of this pilot)

Only after Phase 3A establishes solver complementarity, a new reviewed
protocol may compare ordinary evolution, fixed reserved portfolios, fixed-order
budget recycling, and training-evidence-driven routing. It must explicitly
separate (i) specialist complementarity, (ii) recovery of unused CPU, and (iii)
value of data-dependent routing. No Phase 3B arm or routing rule is frozen or
executed here.
