# Current phased development plan

## Optional postprocessing of fitted coefficients

Callers with a reason to expect small fractions or hundredths can use
[coefficient reconstruction](COEFFICIENT_RECONSTRUCTION.md). The operation
requires an existing model. Automatic search integration, a hard allocator
ceiling and continuous-domain certification remain outside its scope.

## Optional explicit quadratic fitting

An explicit header-only degree-at-most-two fitter is available for applications
that already know the requested family. It remains separate from automatic
family recognition and the ordinary evolutionary driver. Its bounded QR,
residual gate, typed declines, and data-scope limitations are documented in
`QUADRATIC_POLYNOMIAL_REGRESSION.md`; no general search advantage or exact
identity guarantee is claimed.

The corrected rational denominator proposal screen found 2 better, 1 tied,
and 5 worse proposal-arm winners across eight paired comparisons, with zero
recoveries in both arms. The historical pinned post-run verification, scoring,
aggregation, and recovery stages failed; additive retrospective verification
and scoring used the saved outputs. The original whole-offspring experiment is
reported separately. See `research/rational_denominator_mutation_followup_20261201/`.

## User-directed Genetik priorities (2026-11-25)

The task-owned branch from PR #71's merge commit implements configurable
symbolic complexity, custom scalar objectives, a fixed-precision post-search
MDL selector, and whole-box polynomial value/derivative certificates. See
[baseline evidence](BASELINE.md), [objective/MDL definitions](MATHEMATICAL_OBJECTIVES.md),
and [polynomial bound certificates](POLYNOMIAL_BOUNDS.md).

The same assignment still has unimplemented work: three-or-more independent
template sites and named shared functions, and autonomous complex-valued
structure search. Bounded vector objectives are now used by actual Pareto
selection, with independent nondominated-set coverage. The grouped-trajectory
conservation campaign has now run for harmonic and quartic oscillators with a
frozen protocol, whole-initial-condition holdouts, and an exact post-selection
Lie-derivative verifier. All six bounded searches completed but returned no
exact nonconstant invariant and no reference-law recovery. Results, including
the damped control and numerical generator error, are in
[`research/conservation_discovery/README.md`](../research/conservation_discovery/README.md).
The deterministic objective contract rejects roundoff-only apparent
separation. Conservation discovery remains a measured unsuccessful search,
not a completed capability. No external competitor comparison has been frozen.

## Current D5 development status

D4 and the published 0.4.0 delivery are completed history. The additive D5
implementation is locally complete and qualified: scoped iterator-dependent productions,
checked integer mathematics and first-witness search, bounded recurrence models,
scientific scalar functions, conservative symbolic algebra, dimensions and
constraints. See [APIs](ADVANCED_MATHEMATICS_D5.md),
[frozen results](d5-results/RESULTS.md) and [qualification](D5_QUALIFICATION.md).
The optional arbitrary-precision backend remains incomplete and unqualified.
D5 does not promote excluded research optimizers, objectives or mutation strategies,
change defaults, or publish a release. Older status paragraphs below retain their
historical scope. **D6 — Scientific and Multidimensional Discovery** is now
implemented and locally qualified on its recorded gates; the workspace-wide
hygiene check has a documented parent-directory exception. See
[D6 qualification](D6_QUALIFICATION.md) and the retained
[scientific results](d6-results/RESULTS.md). **D7 — Competitor Benchmarking,
Hosted Qualification and Development Release** has completed its frozen local
benchmark, engineering qualification and source-archive preflight on
`qualification/advanced-mathematics-d7`, targeting Genetik 0.5.0. Hosted
qualification passed for the pushed candidate; main integration and
publication remain separate actions. No additional mathematical phase is
introduced.


**Agreed implementation scope complete locally:** cleanup, typed evaluation/evolution,
scientific operators, parsing, scalar templates and calculus 7A/7B/7C. The complete implementation has passed combined calculus hosted qualification;
see [CALCULUS_HOSTED_QUALIFICATION.md](CALCULUS_HOSTED_QUALIFICATION.md). The final
report commit also receives the complete matrix. Remaining actions are review/approval
and execution of the prepared 0.2.0 development delivery. No new mathematical feature phase precedes
that checkpoint. See [CALCULUS_PREFLIGHT.md](CALCULUS_PREFLIGHT.md) and
[RELEASE_PROPOSAL.md](RELEASE_PROPOSAL.md). Older future-work entries below are
historical recommendations or separately scoped possibilities, not delivery gates.

The published v0.1.0 checkpoint is `f9299ea2cb5136d06e2de8f68bb83ecf460ca369`.
Delivery and hosted qualification below are completed history. Phase 1 starts from
that current clean checkpoint; no typed-math work was present to checkpoint.
Existing `ExpressionNode` operator tags are not a completed general typed-value API.

1. **Workspace/repository cleanup** — complete: inventory before action,
   indexed compact archives, stable tools, fresh canonical builds, output hygiene,
   unchanged frozen evidence and public interfaces. See [CLEANUP.md](CLEANUP.md).
2. **Typed values and evaluation** — implemented: additive owned scalars/vectors/
   matrices, fixed ordered schemas, inferred shapes, strict checked CPU arithmetic,
   explicit local limits and faithful inspection/export. See TYPED_EXPRESSIONS.md
   and TYPED_EVALUATION_QUALIFICATION.md for executed local gates. Existing scalar/GA
   contracts remain intact.
3. **Typed evolution** — implemented locally: immutable typed problems, checked
   row/component MSE, generic candidate/preparation/worker integration, constructive
   shape-correct bounded variation, shared coordinate fitting over aggregate
   coefficients and finite search budgets. Five operation-discovery seeds and the
   separate eight-coefficient fixture are in TYPED_DISCOVERY_RESULTS.md and
   TYPED_FITTING_RESULTS.md. Qualification in TYPED_REGRESSION_QUALIFICATION.md.
4. **Scientific functions** — implemented locally: opt-in scalar Sin/Cos/Exp/Sqrt
   and unary Powi exponent metadata0..8, shared checked kernels, scalar/typed
   grammars, bounded discrete exponent variation, fitting exclusion and faithful
   export. See SCIENTIFIC_OPERATORS.md, SCIENTIFIC_RESULTS.md and
   SCIENTIFIC_QUALIFICATION.md. Existing defaults/replays remain unchanged;
   hosted qualification of accumulated feature work passed at the identified candidate
   in [TYPED_SCIENTIFIC_HOSTED_QUALIFICATION.md](TYPED_SCIENTIFIC_HOSTED_QUALIFICATION.md).
5. **Text input and adapters** — bounded scalar/typed expression import implemented
   locally, with canonical round trips, explicit schemas/limits, installed usage and
   a supplied-formula file evaluator. See EXPRESSION_PARSING.md and
   PARSING_QUALIFICATION.md. Optional external adapters remain separately scoped;
   parsing and data formats do not enter the generic evolutionary core. Selected hosted
   qualification of Phases 5/6A is recorded in PARSER_TEMPLATES_HOSTED_QUALIFICATION.md.
6. **Constraints and templates** — Phase 6A implemented locally: one immutable
   scalar scaffold/site, original-index variable/operator restrictions, constrained
   structure search, full-model loss and selected-constant fitting through shared
   preparation/publication. See SCALAR_TEMPLATES.md, SCALAR_TEMPLATE_RESULTS.md and
   SCALAR_TEMPLATE_QUALIFICATION.md. Multiple/repeated holes, shared parameters,
   typed templates, units and general constraints remain outside the agreed delivery scope.
   The combined parser/template hosted checkpoint is recorded in
   PARSER_TEMPLATES_HOSTED_QUALIFICATION.md; this does not expand the one-site scope.
7. **Calculus** — Phase 7A implements bounded first-order scalar input partials
   by forward-mode numerical chain rules, with independent activity, explicit
   unavailable/resource outcomes and strict primal equivalence. See
   SCALAR_DERIVATIVES.md and DERIVATIVE_QUALIFICATION.md. Symbolic trees, gradients,
   higher derivatives, typed Jacobians and gradient optimizers remain outside the
   agreed completion scope; no general symbolic algebra is implied.
   **Phase 7B** now adds supplied value/partial observation channels, weighted
   normalized loss, shared-engine search and coordinate fitting, with the bounded
   anchored-antiderivative campaign in DERIVATIVE_REGRESSION_RESULTS.md.
   **Phase 7C** adds bounded owned root integral models, deterministic proper GK7/15
   evaluation with estimated convergence and explicit failure/resources, full-model
   integrand regression and coordinate fitting. See SCALAR_INTEGRALS.md,
   INTEGRAL_RESULTS.md and INTEGRAL_QUALIFICATION.md. Phases 7A/7B/7C and the
   combined calculus hosted qualification, including final report tip
   `f9f300ed376370b2f476722e4a92888004d8358d`, are completed history; see
   [CALCULUS_HOSTED_QUALIFICATION.md](CALCULUS_HOSTED_QUALIFICATION.md) and its
   retained completion record. The final 0.2.0 delivery remains a separate approval
   checkpoint. No further calculus implementation phase precedes it.
8. **Additional model families** — historical backlog only, outside the agreed
   7B/7C then final-qualification/delivery scope; no additional implementation phase
   is scheduled by this roadmap entry.

Cleanup introduced no mathematical API; Phase 2 added typed evaluation and Phase 3
now adds typed search/refinement. Phase 5 adds bounded text import; 7A/7B/7C
calculus implementation and its combined hosted qualification are complete history.
Optional adapters, additional constraints and model families are backlog outside
that completion scope. Further delivery/platform qualification,
profiling, checkpoint/resume, cache policy and GPU work remain separately scoped.
The remaining sections preserve the historical engineering and experiment record;
old “next”/“unreleased” statements describe those checkpoints, not current status.

---

# Genetik roadmap

The baseline and fitness/publication contracts are implemented and verified. The bounded expression value and strict CPU evaluator are implemented; bounded polynomial structure evolution is also implemented through the shared engine. Bounded deterministic continuous constant fitting and a verified generic multivariate/file-data workflow are implemented; strict division/natural logarithm and mixed-arity evolution are implemented; the first reproducible prime experiment and optional deterministic fitting cadence are implemented. See [BASELINE.md](BASELINE.md) for evidence and API migration.

Historical delivery order (completed checkpoints; current phased plan above):

1. Generic multivariate/data-input milestone — complete; public row API, strict application loader, 2/3-input contracts and all five campaign seeds reported.
2. Strict ordinary division/natural logarithm throughout typed construction, evaluation, variation, limits, export and domain tests — complete; the first prime regression campaign is also complete.
3. Prime regression as an example of generic indexed-sequence regression — first campaign complete, including all weak results and baselines.
4. Refinement profiling and optional cadence — complete; keep interval 1 default, preserve mixed twenty-run results. Checked evaluator workspace profiling/reuse is complete.
5. Local install/export/relocation, compiled quickstarts and version/support policy are complete. The three-job hosted matrix has executed successfully; see HOSTED_QUALIFICATION.md for exact supported combinations and candidate. Development-release review remains next. Checkpoint/resume and acceleration remain separately scoped.

## 1. Baseline, C++20 and first hardening — complete

Acceptance: clean starting-state/environment inventory; unchanged build and bounded example exercised; transitive C++20; tests that fail in Release and integrate with CTest; explicit run-owned seed/state across initialization, selection, crossover and mutation; regression tests; supported local sanitizer run; public-header/downstream consumer checks; documented compatibility. All satisfied on the current Jetson/GCC 13 platform. Wider platform qualification remains milestone 6.

## 2. Evolutionary contracts — fitness/publication and reference constant fitter complete

Implemented: explicit run-owned randomness; private scalar genomes and enforced invalidation; Unevaluated/Valid/Invalid results with finite double scores; independent objective direction; rank selection excluding invalids; staged evaluation, ranking and committed-best preparation; no-throw publication of a viable population; nested operational errors; accurate attempted-evaluation accounting without refunding failed work. Fixed objective/data are assumed for each run. Deterministic fault-injection tests verify committed state preservation and consumed RNG state. See BASELINE.md for the exact scope and compatibility changes.

The expression value/evaluator, candidate/variation bridge and bounded polynomial demonstration are complete. Bounded continuous expression terminals and coordinate constant refinement are implemented independently of ASCII. General real-valued scalar variation and additional numerical solvers remain future work. Raw MSE can now be minimized using the explicit direction; do not confuse score validity with optimization direction.

The symbolic driver now has generation-boundary candidate-call budgets and committed result/counter/stop reporting. General time budgets, cancellation and broader configuration/work reporting remain pending; manual GA callers still own their stopping policy. Budgets charge attempted calls, including Invalid and throwing evaluations, without refunding discarded generations. Preserve the serial publication boundary and no-implicit-retry policy. Constant fitting now charges baseline/probe/invalid/throwing loss and row attempts; a global exhaustion inside a generation discards private work and keeps committed state.

## 3. Bounded mathematical expressions — initial grammar and variation complete

Implemented: a dedicated Expression value with typed postfix nodes for variables, finite double constants, +, -, *; inclusive node/depth/absolute-constant limits; one-root/arity/schema validation; iterative validation/evaluation/export/destruction; private detached storage and strong replacement semantics; strict intermediate-result checking; separate mathematical-invalid/API-error outcomes; faithful locale-independent parenthesized export; and a manually constructed polynomial example. The evaluator has no dataset or RNG access. The operator list is configurable; strict Divide and unary natural Log are now available as opt-in families, with unchanged +,-,* defaults.

See [EXPRESSIONS.md](EXPRESSIONS.md) for the strict evaluator and [SYMBOLIC_REGRESSION.md](SYMBOLIC_REGRESSION.md) for the implemented candidate bridge. EvaluatedCandidate now owns representation-independent fitness/cache behavior; scalar Creature_i and value-owned ExpressionCandidate share Population ranking, staged evaluation, publication, best-seen tracking and failure semantics. GA delegates scalar or expression variation through a defaulted policy; configured expression initialization uses an external factory and the vector constructor.

Implemented bounded random initialization, typed postfix subtree replacement mutation/exchange crossover, destination-depth/node/constant validation, finite proposals and unchanged-parent fallback. All random decisions use the run-owned engine. Checked all-sample training MSE maps invalid predictions/loss arithmetic to Fitness::invalid(); unexpected errors propagate with nested context. Candidate-call budget boundaries count initialization, invalid/throwing calls and reevaluated elites. The search shares publication/selection rather than implementing another transaction loop.

Qualified deterministic tests cover variation/invalidation/ownership, fixed problems, consistent objective/complexity/text ordering, injected failures, all-invalid and budget behavior, and same-seed short serial repeatability. Stochastic polynomial recovery is a separate campaign below. Aggregate training-loss and row counters now include fitting work; per-node profiling remains future work.

Implemented ordinary division and unary natural logarithm with signed-zero/nonpositive domain checks, strict intermediate finiteness and arity-aware structure/limits/export/variation. No protected arithmetic or mathematical-validity resampling. Public C++ grammar and file --operators opt-in retain old defaults/draw order. See [STRICT_ARITHMETIC.md](STRICT_ARITHMETIC.md) and [STRICT_ARITHMETIC_CAMPAIGN.md](STRICT_ARITHMETIC_CAMPAIGN.md): three successful and two budget-limited discovery runs, all retained separately from engineering acceptance. Preserve CPU correctness and the runtime math-library contract before performance work.

## 4. Polynomial symbolic regression — structure search and reference constant fitting complete

Implemented a public data-driven search and polynomial example for y = x*x + x + 1. The fixed five-seed, 128-slot, 250-attempt/32,128-call campaign recovered every declared training/interior/exterior sample numerically, with three post-initialization discoveries and two generation-zero discoveries. No configuration adjustment was needed; held-out ranges were evaluated only after the training-based decision and representative selection. All seed outputs and unsuccessful initial fitness values are retained in [POLYNOMIAL_CAMPAIGN.md](POLYNOMIAL_CAMPAIGN.md) and its raw log. This is evidence for this discrete grammar and sample protocol, not an algebraic proof or universal convergence guarantee.

Implemented optional deterministic coordinate fitting, fixed topology/independent postfix constant occurrences, strict improvements, finite proposal/sweep/loss limits, bounds [-8,8] in the campaign, training-only refinement and checked accounting. Local stops retain earlier improvements; invalid starts skip; operational/global-budget aborts preserve committed state. Controlled dyadic/non-dyadic quadratic fixtures pass within 1,024 calls. In the frozen paired campaign all five enabled seeds recover training/interior/exterior at max error <=1e-6, while none of the five disabled seeds do under the common 100,000-call allowance. Actual work differs and is recorded in [CONSTANT_FITTING_CAMPAIGN.md](CONSTANT_FITTING_CAMPAIGN.md); see [CONSTANT_FITTING.md](CONSTANT_FITTING.md) for API, limitations and counters.

Generic multivariate/data-input extension is complete: arbitrary positive input dimensionality (zero-input constants retained), fixed input order, one scalar target, typed variable-preserving variation, dimension-independent constant fitting and exact separate-problem cache rules. No core restriction or defect required a library change. A bounded application-layer unquoted table loader and small file-search CLI accept caller-selected ordered inputs, target, seed/loss budget and separate evaluation files; in-memory and parsed paths share the public search. Two/three-input contracts, round trips, malformed files, same-seed counters/RNG and downstream consumption are qualified. The frozen affine two-input campaign recovers training/interior/exterior on every seed without adjustment; see [MULTIVARIATE.md](MULTIVARIATE.md) and [MULTIVARIATE_CAMPAIGN.md](MULTIVARIATE_CAMPAIGN.md). This is sample agreement, not a universal search guarantee.

Strict ordinary division/natural logarithm are complete and qualified across construction/evaluation/export, mixed-arity variation, fitting/domain failures, budgets/publication and downstream/file workflows. Prime regression is now implemented as a generic-module example using the protocol below; see PRIME_REGRESSION.md and PRIME_CAMPAIGN.md. Keep stronger numerical solvers separate from this extension. Track error and complexity separately; a small bounded accuracy/complexity archive remains pending. Do not conceal a complexity penalty inside reported error.

Acceptance: useful bounded polynomial experiment, tested fit rollback on failures/worsening, matching evaluator/export semantics and reproducible reporting. Any input/output normalization derives only from fitting data and includes the inverse transformation in the exported standalone model.

## 5. Generic sequence regression and prime experiment — first campaign complete

### Data and application boundary

The user-facing example accepts a plain numerical list, builds one-based (index, value) pairs, and runs the generic regression pipeline. It returns candidate standalone expressions, generated sequences and metrics. Sequence loading/pairing remains generic; sieve generation, primality diagnostics and reference checking belong outside the evolutionary core.

Generate at least the first 1,200 reference primes deterministically, keeping integers exact in the dataset. Verify the sieve independently (for example trial division) and against [OEIS A000040](https://oeis.org/A000040), [indexed reference table](https://oeis.org/A000040/b000040.txt). Required indexing fixtures: 1 → 2, 2 → 3, 3 → 5, 1000 → 7919. The expression takes n, never a prime value; evaluate it directly by position. Reference generation may use a sieve. Candidates receive only n, permitted constants and declared operations: no target-array lookup, prime generator, hidden reference access or primality repair.

Allow configurable operators including +, -, *, ordinary / and natural log, with the numerical semantics from milestone 3. Default search initializes independent allowed structures and discovers combinations. Any initialization from a known prime approximation must be a separately labeled experiment. Do not force evolution to follow a fixed known-prime formula.

### Fitting and untouched extrapolation

1. An optional future development protocol may use an ordered internal split, e.g. fit 1–800, validate 801–1000. The first implemented campaign instead fits all 1–1000 directly; none of that prefix is a holdout. Any random split within the first 1,000 is an additional interpolation experiment.
2. Choose the search/fitting/selection procedure using only that prefix. Freeze seeds, budget, vocabulary, complexity limits, normalization, fitter and selection policy before assessing later indices.
3. Clearly label a final fit using all first 1,000 observations and report reconstruction on indices 1–1000.
4. Freeze candidate expressions and their selection before evaluating indices 1001–1200. Report extrapolation separately. Do not tune using this range while continuing to call it untouched. If used for development, disclose that and reserve a new later range before subsequent testing.

### Objective, rounding, and reporting

Use continuous mean squared error initially: sum of squared residuals divided by the full sample count. Specify an invalid-candidate policy giving invalid evaluations no selection advantage; never silently reduce the denominator. Report raw prediction errors even when rounded matches occur. If normalization is used, report errors in the original target units and export the inverse transform.

Fix integer reporting to nearest integer with halfway cases away from zero (`std::round`). Check finiteness and representable integer range before conversion, including boundary behavior where double cannot represent an integer limit exactly. Keep out-of-range and domain errors as invalid predictions; tests must cover NaN, infinity, huge values and halfway cases. Compare predictions at the same sequence position. No nearby-prime repair in this experiment; any later repair is a distinct algorithm.

For each range and candidate report:

- MAE, RMSE, maximum absolute error and mean relative absolute error (prime targets are positive; generic zero targets need an explicitly declared relative-error policy).
- Rounded exact-match count/rate, invalid prediction count, duplicates (declare count convention), and adjacent violations of strict increasing order in rounded values. Invalid conversions must be visible rather than silently omitted.
- Node count, depth, fitted-constant count and constant values. Retain a bounded accuracy/complexity archive.
- Expression/exported standalone model; raw and rounded generated sequences; seed, complete configuration and execution mode; total work including constant fitting and failed evaluations, elapsed time and stopping reason.

### Baselines and repeated runs

Use identical fitting data and evaluation ranges for a fitted constant, fitted linear model, low-degree fitted polynomial (predeclare degree and solver), and n*log(n). The last is a fixed asymptotic formula, with n=1 defined ordinarily as 0. A refined logarithmic approximation may be added with explicit small-n domain handling and labeling; it must not dictate the evolved grammar or initialization.

The implemented first campaign uses the superseding declared seeds **[0, 1, 2, 3, 42]**. Before running, record numerical budgets (population/generations, node/depth/constant limits, fitter iteration/evaluation caps, total evaluation-work cap, archive size and any time cap), solver versions and all configuration. The first campaign selected 100,000 actual loss calls per seed from a separate runtime-only 4,096-call pilot; population 64, generation ceiling 2,000, nodes 31/depth 6, five operators and accepted optional coordinate fitting. Full fixed settings, all five outcomes and five fitted/fixed baselines are recorded in PRIME_CAMPAIGN.md. Scaling is predeclared u=n/1000, v=p/10000, inverse output 10000*g(u), all application-only. No target templates, lookups or repair enter candidate search. Report every run including unsuccessful ones, distribution of outcomes and computation used. Baseline comparisons establish what structure evolution contributes; avoid selecting the best seed using extrapolation.

Acceptance: independently checked exact data; verified indexing; bounded structure and constant search; prefix reconstruction and separately frozen extrapolation report; identical-data baselines; complete metrics and invalid accounting; declared repeated-run budgets; no hidden answer access or repair. Matching a finite prefix and predicting later primes are separate empirical results. Claims about all primes require mathematical justification beyond these experiments.

First campaign acceptance is complete: exact offline sieve/trial-division reference,
validated supplied prefix, full-precision generic file workflow, fitting-only selection,
frozen baseline/model assessment, safe int64 rounding and complete raw-unit metrics/
prediction tables. All five runs use the loss cap; only 8–12 generations publish.
Representative seed 2 approaches the separately fitted logarithmic baseline, without
an established accuracy advantage or exact-prime recovery. All unsuccessful results
are preserved. The 1001–1200 range is now examined; do not call it fresh after informed
tuning. A bounded accuracy/complexity archive, stronger numerical solver, and an
800/200 development/refit study remain future work, not implemented claims.

Historical recommendation after the first prime campaign (profiling/cadence now
completed below): inspect evaluator/refinement work under unchanged immutable-
problem/publication contracts. Cache policy remains a separate decision. The
measured call allowance is mostly spent refining fewer than 13 generations, not on
invalidity or rejected structure. Reserve a new later range for future informed
extrapolation assessment. Keep production delivery below on the roadmap; no GPU work
before representative CPU profiling.

## 6. Library delivery — local and selected hosted qualification complete

Implemented the header-only Genetik package and canonical Genetik::Genetik source/installed target, retained source genetik_lib, GNUInstallDirs metadata, relative install includes, consumer frontend/language strict-FP requirements and private development flags. Ordinary and relocated multi-TU consumers/quickstarts pass after disposable producer removal. Version 0.1.0 remains unreleased; SameMinorVersion/ARCH_INDEPENDENT behavior and required-component rejection are tested. Exact minimum CMake 3.16.0 and current 4.4.4 pass locally with GCC13. API/support/release guides and a pinned three-job workflow are present. The subsequent hosted matrix has now verified selected Clang/x86 and GCC/x86/ARM combinations; see HOSTED_QUALIFICATION.md. Do not extend that claim to untested combinations. See DELIVERY.md, PACKAGING.md and SUPPORT.md.

Checkpoint/resume remains a separate subsequent task. Specify serialization of engine state (not only original seed), population, objective/cache state, work counters, configuration and archive. Test interrupted/resumed equivalence under declared supported conditions. Add useful cancellation and result persistence before promising resumability.

## 7. Further profiling and performance — separately scoped

Profile representative CPU runs and evaluator/constant-fitting workloads. Improve measured bottlenecks under correctness/repeatability tests. Consider batching, parallel execution and Jetson GPU acceleration only with a declared execution/random-stream model, measured benefit, numerical qualification and an already correct CPU reference. Do not assume CUDA or threading is justified by this hardware alone.

## Refinement cadence and profiling — complete

Implemented positive/default-one fitEveryGenerations in the shared private
preparation path, initialization generation zero and prospective committed schedule,
fresh ordinary scoring between scheduled generations, role/work accounting and
optional bounded exact-repeat/timing observation. No cache or optimizer replacement.
All ten controls match accepted numerical results/legacy counters; paired raw and
prepared initialization and two profile/control RNG/work comparisons match.

See [FITTING_CADENCE_RESULTS.md](FITTING_CADENCE_RESULTS.md): interval 4 publishes
more generations on every seed, but fitting-MSE wins/losses are 3/2 on both problems,
strict-arithmetic recovery falls 3/5 to 2/5, and paired median runtime ratios exceed
one. Keep interval 1 as default. Prime's fitting-selected representative worsens
with interval 4; all results, including misses, are retained. No evaluation-driven
tuning was performed; indices 1001–1200 remain an examined benchmark.

That recommendation is now completed by invocation-local evaluation workspace
reuse; see EVALUATION_WORKSPACE.md. Allocation counts drop from one per visited row
to one per loss; fixed-work timings support keeping the change, and accepted
numerical/search outcomes and work/RNG counters match exactly. The inclusive
97.5% region was not itself evidence that allocation dominated.
Exact input/result reuse is a separate later decision: observed repeat no-change
work is measurable (~4.5% prime/~6.9% arithmetic calls), but inherited fitted outputs
can still improve. Any cache needs exact content/constraints/problem/configuration
identity and explicit budget semantics. No already-optimized flag, cache, new solver,
algebraic rewrite or GPU execution is implemented. Production packaging/platform
qualification/documentation and checkpoint/resume remain pending.


## Checked evaluation workspace — complete; delivery is next

Measured a fixed polynomial/prime/arithmetic/mixed/boundary/domain corpus against
archived accepted headers before changing storage. One internal, loss-owned vector
now retains capacity across rows, through the same strict interpreter as public
single-point evaluation. No arithmetic, validation, reduction, cache, RNG or budget
changes. Independent finite bits/invalidity/errors/row work match, including full
prime seed-2 and arithmetic seed-42 control replays and a short cadence-4 check.
Five paired fixed-work batches show useful multirow gains; noisy/slower single-row
cases are retained. See EVALUATION_WORKSPACE.md and evaluation-results.

The delivery scope below is now locally implemented (DELIVERY.md): install headers and exported
CMake targets/package configuration; verify a clean separately configured consumer
against an installed prefix; declare supported compiler/platform versions and add
CI coverage; publish API/ownership/numerical documentation and a release/versioning
policy with license notices. Start from the qualified C++20/strict-FP CPU behavior.
Checkpoint/resume needs its own state/equivalence design rather than being implied
by packaging. Exact-result caching, cross-loss storage, stronger solvers, expression
compilation, algebraic rewrites and GPU execution remain separate decisions.


## Delivery completion and next release-readiness task

Install/export, isolated relocated consumption, compiled scalar/symbolic quickstarts,
source-parent behavior, minimum CMake, public API index and coherent 0.x source/
numerical compatibility policies are complete locally. Historical campaign evidence
and exact reference files are preserved. Captured Jetson bits remain opt-in outside
that qualified environment; portable contracts and within-build determinism run in CI.

Next: execute and review the configured GCC13/x86 minimum-CMake, Clang18/x86 sanitizer
and native ARM64 jobs, investigate actual differences, then apply the documented
release checklist before any explicitly authorized push/tag/publication. Broader
platform/stdlib qualification remains pending. Packaging does not imply checkpoint/
resume, ABI stability, new solvers, cross-call caches, compiled expressions or GPU
execution; keep those as separately measured/designed future decisions.

## Generic OOP qualification and organization

The public value-owned candidate/preparation and runtime algorithm hooks are audited
in ARCHITECTURE.md; installed permutation qualification exercises a non-regression
representation. Virtual roulette dispatch is repaired while default serial behavior
is retained. Next implement the generic bounded execution layer in CONCURRENCY.md:
serial default, consistent eventual --threads N, exclusive worker state, explicit
admission/draining/failure guarantees and TSan/performance qualification. No runtime
population concurrency exists today. Preserve all historical campaign outcomes.

The organized source/output layout is recorded in ORGANIZATION.md; accepted campaign
artifacts and executable names remain unchanged. OOP_QUALIFICATION.md records the
repeated delivery and serial compatibility gates. Next: implement CONCURRENCY.md,
then execute hosted support qualification and production-delivery checks. Checkpoint/
resume, cross-call reuse, stronger solvers and GPU execution remain separate work.

## Generic CPU concurrency — implemented

ExecutionContext now owns a bounded reusable pool; RandomContext execution defaults
to one. Coordinator retains RNG/variation/order/publication and virtual selection.
Private candidate/refiner factories, checked shared loss admission, stable collection,
cooperative batch cancellation and drain/error precedence are implemented. Historical
serial-only statements above describe the OOP checkpoint. See CONCURRENCY.md and
CONCURRENCY_RESULTS.md for API, local tests/TSan, throughput and limitations.
Next: review the first development release using executed hosted qualification,
then prioritize measured remaining costs; caching, stronger optimizers, expression
compilation, checkpoint/resume and GPU execution remain separate decisions.


Hosted qualification now has actual passing jobs for the repaired implementation,
including minimum CMake, isolated installed consumers and separate TSan. See
HOSTED_QUALIFICATION.md for failure repairs, exact environments and test accounting.
Proceed to development-release review and broader supported-platform qualification;
no tag/publication is implied. Preserve recorded benchmark scope and keep caching,
new optimizers, rewriting, compilation and GPU execution separately scoped.

## Post-delivery operational milestone: run observability and checkpointing

Human prime progress, separate Unicode/LaTeX formatting, JSONL diagnostics, explicit
generic committed-state capture/restore, scalar-expression codec and durable POSIX
checkpoint/resume are locally implemented. Qualification is recorded in
RUN_CHECKPOINTING_RESULTS.md. This adds no mathematical phase; the agreed calculus
implementation and historical delivery remain complete. Hosted qualification of
this operational feature remains separate from local evidence.


Operational polish/preflight: presentation precision and readable limits/metrics,
parent-directory durability, bounded SIGKILL recovery and0.3.0 release preparation
are locally implemented and the operational matrix passed on the qualification
branch. See CHECKPOINT_HOSTED_QUALIFICATION.md for exact scope and final-tip gates.
Next is approval and execution of the prepared 0.3.0 delivery, after the final
report tip passes and its source assets are verified. No new mathematical or
operational feature phase is introduced.


## Discrete release D4 (historical checkpoint snapshot)

D1–D3 implementation and original evidence are integrated selectively from the
preserved research history into a clean0.3-based0.4 candidate. See
[exact scope](DISCRETE_RELEASE_INTEGRATION.md), [release proposal](RELEASE_0.4.0_PROPOSAL.md)
and [migration](releases/0.4.0/MIGRATION.md). The agreed implementation scope is
complete at this historical checkpoint. The D4 local/hosted qualification and
delivery review described here were the active work at the cited commits; D5,
D6 and D7 subsequently proceeded as described at the top of this roadmap.
Upload and final publication are separate approval boundaries. Local evidence and exact asset/candidate identities are in
out/runs/discrete-d4/preflight; hosted claims require actual runs on the final tip.


## D4 hosted discrete qualification (historical completion snapshot)

Clean0.4 D1–D3 candidate c7ffaee0ef9763f789464d4863fca86db3df4ea5 passed all
three hosted jobs:71portable contracts each,15TSanselections three times plus
five complete contracts. See [measured scope](DISCRETE_HOSTED_QUALIFICATION.md).
The final report tip was to receive its own complete matrix; exact completion,
runs and assets are recorded under out/runs/discrete-d4/hosted. Implementation
scope and D4 final delivery review were completed in that historical series.
The paragraph above records the status at the original D4 report commits and
does not describe the current D5–D7 checkpoint. Existing historical
qualification statements retain their original SHA scope.


## I1 native Python interoperability (local completion)

I1 adds an optional native Python extension and an sklearn-compatible estimator
that call the existing C++ symbolic-regression API. Native core defaults and the
generic GA remain unchanged. Local Python packaging, the pinned SRBench adapter
smoke, and scoped native/Python verification are recorded in
[I1 interoperability](I1_PYTHON_INTEROPERABILITY.md) and
[I1 qualification](I1_QUALIFICATION.md). Qualification is limited to the
recorded Linux AArch64/Python 3.12 environment; this work is not published.
Next action is a separate release integration and qualification proposal; no
release preparation or publication is implied by I1 completion.


## I2 Python interoperability release qualification (local candidate)

The I2 candidate upgrades version metadata to 0.6.0 and qualifies the optional
Python extension, estimator, SymPy export, SRBench adapter, native compatibility
and distribution artifacts without changing the search algorithm. Local test
and platform claims are limited to those recorded at the exact final candidate
SHA in `I2_QUALIFICATION.md`. Hosted x86-64/ARM64 qualification remains a
separate approval boundary; no remote upload, integration, tag or publication
is implied by this local work.

## M3 mixed numerical expressions — local research implementation

`MixedExpression` now provides bounded typed integer, binary64, and boolean
expressions with exact integer fitness, typed variation, and checkpoint
continuation. The synthetic evolution qualification passed its implementation
and determinism checks but did not recover the synthetic target (3/16 training,
0/8 held out for the frozen seed). The five-seed prime campaign was not run.
The direct-formula representation is available; a campaign application and
frozen resource protocol remain proposed next work. See
[implementation](M3_MIXED_NUMERICAL_IMPLEMENTATION.md) and
[qualification](M3_MIXED_NUMERICAL_QUALIFICATION.md).


## C2.3 constructive multivariate rational regression (optional capability)

An additive public C++20 header exposes the qualified two-input, total-degree-two
normalized rational fitter in `genetik::multivariate_rational`. It reuses existing
Householder QR and optional LM, defaults to QR, and keeps fit/domain work bounded.
The generic GA, scalar rational API, recurrence synthesis, RNG, checkpoints and
search defaults are unchanged. Domain certificates are fail-closed under the
qualified strict IEEE-754 runtime conditions and concern the fitted denominator
only. C2.2 evidence supports clean recovery and bounded noisy predictions away
from poles; noisy structure selection and near-pole extrapolation remain limited.
See `CONSTRUCTIVE_MULTIVARIATE_RATIONAL_REGRESSION.md`; this is an optional
capability and does not claim general rational discovery.

## Engineering Foundation (repository workflow)

Delivered repository-wide C++ formatting/lint guidance, test-category labels,
contributor documentation, and a bounded first-search consumer example. These
are maintenance improvements; they add no mathematical feature or runtime
dependency. See [testing](TESTING.md), [coding standards](CODING_STANDARDS.md),
and [contributing](../CONTRIBUTING.md).

## Joint multi-component templates (optional capability)

The additive two-site scalar-template interface freezes the known outer
expression scaffold and jointly evaluates independently generated component
expressions through the existing regression search path. It performs no
automatic decomposition and leaves the single-site template and generic GA
unchanged. The bounded fixed-seed comparison is reported in
`MULTI_COMPONENT_TEMPLATES.md`; it is not evidence of broad superiority.

## Reusable exact discrete components

The optional `DiscreteExpressionComponents.hpp` header retains immutable typed
components in a bounded acyclic construction graph and materializes them into
ordinary `DiscreteExpression` trees for execution/export. It supports reusable
Int64/Bool substructures, including closed bounded reductions, while preserving
the existing evaluator and its occurrence-based work. This is a representation
capability, not a new search algorithm; prior compositional experiments did not
show improved exact-recovery rates. See `DISCRETE_EXPRESSION_COMPONENTS.md`.

## Bounded conditional composition (optional capability)

The additive `DiscreteConditionalComposition.hpp` capability composes an
explicit finite set of declared Boolean predicates and available Int64 branch
components against a finite exact specification. It provides deterministic
candidate ordering and explicit candidate, structure, evaluator-work, memory
estimate, and cancellation bounds without changing the generic GA or its
defaults. Exact finite training agreement is not a universal equivalence claim.
See `BOUNDED_CONDITIONAL_COMPOSITION.md`.

## Bounded conditional grammar synthesis (optional capability)

`DiscreteConditionalGrammarSynthesis.hpp` deterministically enumerates typed
predicate and branch pools from a declared finite grammar, then reuses the
conditional selector above. Expression size/depth, pool construction, candidate
combinations, cumulative evaluation work, logical memory estimate, and
cancellation are bounded. Qualification demonstrates arithmetic and modular
piecewise constructions on training observations with separate held-out
assessment. This is deterministic bounded synthesis, not a claim of universal
equivalence or improved stochastic search. Boolean conjunction, disjunction,
and negation may be enabled as bounded lazy-`IfThenElse` predicate compositions;
the default remains atomic predicates. Matched controls recover composed
modular/comparison conjunctions and independent-condition disjunctions where
atomic predicates fail within the same bounds. See
`BOUNDED_CONDITIONAL_GRAMMAR_SYNTHESIS.md`.

`maximumConditionalNesting` is an additional opt-in grammar bound for Int64
conditionals inside generated output branches; zero keeps the established single
selector default. Two frozen three-region families recover exactly, including a
guarded `INT64_MIN` overflow case, while matched one-selector controls remain
partial. A multivariate pair-of-moduli control exhausts the one-million selector
tuple bound before candidate evaluation under the historical selector. A separate
opt-in partition-directed selector now recovers that fixed multivariate training
table and its held-out rows using 153 structural-class joins, while the historical
one-million tuple-cap result remains unchanged. The new mode preserves exhaustive
score/node/index selection when it completes and has a separate one-million join
budget with fully charged partition/index work. It does not establish universal
equivalence or broad family recovery. The next priority is independent multivariate
controls that distinguish finite-sample ambiguity from structural synthesis limits;
keep the current operators and nesting bound fixed. See
`MULTIREGION_CONDITIONAL_PROTOCOL.md`.

## Boolean predicate pool optimization

Root moves, typed finite-training signatures, and shared integer cache entries reduce
estimated logical peak bytes by about 56% on both frozen controls. A bottom-up typed
training-trace cache then reduces charged work by 45.1% and 43.3% on those controls,
at the cost of 31.3% and 36.1% more estimated logical memory. Differential tests
cover checked Int64 operations, invalid rows, lazy conditionals, cancellation, and
resource limits. Runtime is measured separately. The next mathematical priority is
to improve exact recovery within the existing grammar by reducing the search space
through sound specification constraints, with matched controls and explicit cost
accounting. See `BOUNDED_CONDITIONAL_GRAMMAR_SYNTHESIS.md`.
# Regression priority

Complex-coefficient fitting shipped in PR #65. Opt-in user-defined scalar
operators now support unary, binary, and ternary primitives, including analytic
first partials in coefficient fitting. Do not infer additional complex support
from the real-valued LM and derivative paths.

## Rank-aware scalar fitting extension

Ordinary scalar symbolic regression can now opt into deterministic numerical
rank selection before LM coefficient refinement. The feature is qualified on
redundant and full-rank synthetic topologies and is exercised during ordinary
grammar search. Checkpointed scalar runs remain on the default policy until the
checkpoint codec can represent selector work without invalidating prior
payloads. See `RANK_AWARE_REFINEMENT.md` for the measured outcomes and limits.

An opt-in ordinary-LM fallback is implemented and has deterministic direct,
search-path, sanitizer, and installed-consumer coverage. It retries only an
unchanged singular fit and shares fitting/search allowances. Its prospective
paired autonomous-search benefit remains unknown: synthetic pipeline admission
refused before target execution. Keep the production default off until that
comparison is admitted and measured. See `RANK_AWARE_LM_FALLBACK.md`.

## Post-search linear combinations

An opt-in post-search fitter now tries a bounded intercept plus one or two
expressions already retained by the ordinary training search. It uses unweighted
MSE and the existing bounded Householder least-squares solver, then admits a
normal checked expression only when the grammar and full expression limits
accept it. The original winner is preserved on failure or lack of improvement.
The exact supplied-term fixture and public-path synthetic results are
documented in `POST_SEARCH_LINEAR_COMBINATION.md`. Autonomous target value and
the cost/benefit of larger retained pools remain unmeasured; no production
default is enabled.
