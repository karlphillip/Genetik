# Phase 3A solver complementarity feasibility report

## Decision and scope

This assignment verified historical complementarity, inventoried current
capabilities, and qualified a small benchmark-only adapter on deterministic
engineering fixtures. It did not run the prospective 24-dataset pilot, modify
production headers/defaults, push, or open a PR. The proposed pilot is in
`PROTOCOL.md`.

## Baseline and isolation

The fetched `origin/main` is `531d4536864ba186459c359b2f2dd882192446be`,
tree `beb66320fd23d9cbb31adb6cb90ccaf4f410b1ca`, parent
`bbdd94bb531a451ffcc37e8a0b48bdceba854635`. It is the expected PR #148 merge.
The approved simplification commit `b1a68d51bc469ea8e096b29b871c2fc0ad954302`
is an ancestor of main. The primary checkout was already at that main and
remained clean in tracked state. Its pre-existing untracked `Genetik/` and
`Genetik-data/` directories were left untouched.

This investigation is on `investigation/phase3a-solver-complementarity-20261231`
in `out/worktrees/phase3a-solver-complementarity-20261231`, created at the
exact main SHA. The full read-only branch audit was run from the repository
root; it found the expected large preserved local research ref/worktree set.
No other branch or worktree was changed.

## Historical cascade reconciliation

I independently read the immutable 648-row fresh `scores.tsv` at nonlinear
cascade evidence commit `72f0093f930646fbf8d9ead9246f2bc936b2eaa4`. For each
dataset/arm, the recomputation used the report's strict rule: `status=success`,
axis and corner checks true, and finite training, interpolation, and wide MSE
each `<=1e-24`. The resulting cross-tab is:

| S strict | H strict | Dataset count |
|---|---|---:|
| yes | yes | 53 |
| yes | no | 59 |
| no | yes | 3 |
| no | no | 47 |

There are 162 distinct dataset IDs and all four X/S/H/C records are present
per ID. The S∪H set is 115/162. The C set is also 115/162, with zero C-only
and zero union-only IDs: the archived C strict hits are exactly the per-case
union of the recorded S and H strict hits. The result is a retrospective
set-union statement about these archived outputs and that frozen criterion.
It does not show that current main reproduces those outputs, that a live
portfolio can choose the right candidate with training data, that the union
fits one solver's CPU budget, or that its equations are symbolically identical.

The report for that evidence records 648/648 selected outputs disproved by
its interval counterexample checker. Thus these are numerical strict hits,
not mathematical identities. The old cascade C was a training-routed
simulation (and had a separate invalid-domain caveat), not a direct test of
today's public APIs.

Relevant later work includes the production nonlinear-composition API and its
164-output differential qualification; nonlinear pair and composition
retrospectives; pooled coefficient reconstruction; and coefficient ambiguity
guards. These add bounded, explicit capabilities but do not convert the
historical cascade into current-head evidence. In particular, nonlinear
composition is one narrowly specified 3-variable/128-row family. The
coefficient reconstruction/guard work starts from an already generated
expression, and so is a fitting/identification adjunct rather than an
independent structural solver.

## Corrected capability inventory

| Capability | Role and supported family | Data/objective and grammar | Budget, determinism, failure limits | Evidence / limitation |
|---|---|---|---|---|
| `symbolicRegression()` | General stochastic structural search over ordinary scalar expression trees; the broad fallback. | Ordered multi-input rows; caller's `ExpressionGrammar`, `ExpressionLimits`, objective; MSE by default, with other supported objectives. | Default population 128, 250 generation attempts, 32,128 candidate evaluations; fitting, final refinement, Pareto/complexity selection, initializer slots are opt-in. Caller-owned `RandomContext`; deterministic for same build/seed/settings. A run returns a typed stopping reason/best committed model; unexpected operational errors propagate. Candidate/loss work is bounded, but defaults are not a process-CPU contract. Cancellation is via run-owned execution context. | Baseline and numerous fixed-seed tests; results are highly grammar-, seed-, and budget-dependent. It can express structures no specialist knows, but may spend most calls on poor topologies. |
| `fitQuadraticPolynomial()` | Independent deterministic fitter for all monomials through total degree 2. | Unweighted MSE only, nonconstant response; 1–8 variables, at most 10,000 rows, requires Add and Multiply. Complete 45-column maximum basis, then support prune/refit, with caller grammar and expression limits. | 64 MiB conservative estimated workspace and 100m work-unit hard caps (config may lower); Householder QR, pivot/condition and normalized training-SSE gates; no RNG. Typed refusal reasons, no candidate on refusal. No cancellation parameter. | Fixed contracts and archived audits. The published audit documents a material dataset-count discrepancy and incomplete row-by-row historical records; it is not evidence of broad generalization. |
| `fitRationalFunction()` / rational symbolic initializer | Independent 1-D normalized polynomial quotient fitter; the initializer wrapper is a distinct role. | One input, unweighted SSE/MSE; numerator and denominator degree up to 3, at most 8 free parameters; denominator constant normalized to 1; Add/Multiply/Divide and Powi when degree needs powers. | Defaults: 10,000 rows, 32 MiB estimated workspace, 1m arithmetic operations, 50m estimated/charged linear-algebra operations; optional LM. Deterministic, no RNG in fit. Status and retained completed models/work on resource stop; no cancellation parameter. | S13/S13.1 replay retained degree pairs/finite heldout predictions on ten rational task/track inputs. Noisy improper/pole-adjacent extrapolation remained inaccurate. Does not fit arbitrary rational topology or denominators with a different normalization. |
| `genetik::multivariate_rational::fit()` | Independent 2-D rational polynomial fitter, omitted in the earlier inventory. | Exactly two input variables; unweighted MSE; numerator and denominator total degree ≤2, up to 11 parameters, denominator Q(0,0)=1; Add/Multiply/Divide, Powi for degree 2. | Defaults: 10,000 rows, 32 MiB estimated workspace, 10m arithmetic and 100m linear-algebra limits; optional LM. Deterministic Householder QR with pivot/conditioning checks, optional LM and training-only complexity-weighted score. No RNG or cancellation parameter. Returns family failures/work and selected model. Domain assessment can be valid/invalid/uncertain, not an absolute proof if uncertain. | Contract fixtures include linear, full bivariate quadratic, proper/improper rational, rank/conditioning, and independent expression checks. This is a fixed 2-D family, not a generic rational search. |
| `fitNonlinearPair()` | Independent deterministic dictionary-and-pair fitter for two-term nonlinear forms. | Exactly 128 unweighted-MSE rows; 2–3 variables, inputs `[-2,2]`, finite targets `|y|<=1e8`; expression envelope up to 31 nodes/depth 8/constants magnitude 2; caller grammar must admit the result. | 599,352 max pair visits at 3 variables (106,358 at 2); 768 expanded features, 12 starts, 1,536 loss attempts and 32 QR checks. No RNG; cooperative cancellation through borrowed `ExecutionContext`; typed refusal and partial work, no provisional expression on refusal. No process-wide RSS guarantee. | Prior bounded synthetic results show recoveries on dictionary-covered pair families; full nonlinear cascade found a strong covered-family numerical advantage, while selected candidates were not interval-proved identities. Dictionary coverage remains narrow. |
| `fitNonlinearComposition()` | Independent deterministic solver for one fixed three-variable composition family. | Exactly 128 unweighted-MSE training rows; finite inputs in `[-1,1]`, targets bounded; fixed Add/Multiply/Sin/Cos/Exp dictionary, supported envelope 31 nodes/depth 8/constants magnitude 2. | 52,992 screen visits; eight ordinary starts and conditional retry policy; up to 1,152 combined fitting attempts; reconstruction ceilings and estimated screen storage in config. No RNG; cooperative cancellation; refusal/cancel returns no provisional expression and keeps stable partial counters. Workspace is an estimate, not total allocation/RSS. | 164-output public API differential replay and exact contracts. Earlier fixed-panel composition-family results do not establish a general solver; outside-dictionary structures still fail. |
| `automaticSeparableRegression()` | Detector plus constrained two-site evolutionary scaffold; not a deterministic closed-form solver. | Two scalar variables on a complete rectangular grid; additive `f(x)+g(y)` or multiplicative `f(x)g(y)` hypothesis only; configurable components/grammars; common ordinary search objective. | Detection default ≤4,096 observations, 1m mathematical ops, 1 MiB estimated memory. Deterministic detector; search is seeded/stochastic, with caller search budget and `RandomContext`. Detector can refuse/return uncertain/ambiguous; search runs only for a unique supported hypothesis. | In a 72-run clean/noise comparison, automatic search returned 4/10 clean models, with 1 exact canonical training/structure recovery; it returned 0/20 noisy models because strict detection rejected all noisy grids, including true separable ones. In the 6-positive bounded-noise follow-up, hypotheses were detected 6/6, but downstream exact structure recovery was additive 3/12 and multiplicative 0/6. These small suites show noise sensitivity and a downstream assembly limit, not broad superiority. Mixed `x+y+xy`, arbitrary sums of products and general surfaces are out of family. |

Other mechanisms should not be counted as independent solvers:

* `InitialExpressionProvider`, random constructive initialization, and
  `rationalInitialExpressionProvider()` inject starting candidates into GA.
* `MultiComponentTemplateRegression` searches a caller-supplied fixed
  component scaffold; automatic separability uses it after its detector.
* `ConstantFitting`, rank-aware fitting, and Levenberg–Marquardt optimize
  constants for an existing expression/topology. Optional objectives include
  MSE, weighted MSE and Huber where their contracts permit. They do not add
  missing operators/subtrees. Rank-selection/LM counters are solver-local.
* `reconstructCoefficients()` and `refineCoefficientsWithGuard()` adjust
  literals of an existing expression under bounded, caller-visible rules; they
  do not generate topology. Guarded refinement targets strict binary64
  execution behavior and should not be conflated with real-function identity.
* `PostSearchLinearCombination` combines a bounded pool of already retained
  expressions by QR and an intercept. Its recall is limited by the expressions
  the search supplied.
* `ExpressionSimplification` is a deterministic postprocessor with exact and
  checked-binary64 policies. It folds constant subtrees, not structural
  features. Exact real-function and strict binary64 semantics differ.
* `SymbolicSelection` freezes a choice among already scored training models;
  complexity/node/text keys resolve ties. It is not a family router.

`LevenbergMarquardt` and rank-aware selection are reusable numerical kernels,
not full model-family discovery. Rational and specialized solvers use QR/LM
under different admission rules. Their loss units/work counters are not
interchangeable.

## Benchmark-only adapter and qualification

`adapter.cpp` invokes the public API selected by CLI on only its supplied
training bytes. It binds a record to solver, static configuration ID, fixture,
seed, SHA-256, dimensions and row count. The common scorer evaluates the owned
returned `Expression` against every training row with the ordinary checked
expression evaluator, reports invalidity separately, and records nodes/depth.
For `rational2`, the complete `model.expression` is exported, not a reconstructed
numerator/denominator approximation. A `toString()`/`parseExpression()` round
trip must preserve representation. No solver receives heldout data.

The original (pre-correction) `qualify.py` suite made 21 records. Positive
known controls: quadratic, pair, composition, univariate rational, bivariate
rational, separable detector
plus short GA, and ordinary GA. The five bounded algebraic/specialized success
fixtures returned valid, representation-consistent expressions and finite
common rescoring. Pair, composition, quadratic, and rational2 native/common
MSEs matched to the declared tolerance; the 1-D rational control matched
exactly. Evolution and the separable component search completed at their
small engineering budget and returned common-scorable expressions; the test
does not require target recovery from these short stochastic searches.

The negative controls distinguish unsupported input dimension/row contracts
for composition, pair, both rational fitters and separability from attempted
native refusals. Additional checks observe a quadratic grammar refusal,
quadratic/pair/composition resource refusals, constant and rank-deficient pair
refusals, a negative-domain `log(x0)` candidate rejected by common rescore,
malformed input classified as an operational exception, exact repeatability
of all seven positive invocations, and unchanged documented ordinary-search
defaults. Successful expressions preserve a faithful serialization roundtrip.

The saved result file is `results/qualification.jsonl`. Aggregate child
process CPU reported there for the completed final qualification is 0.432820
seconds; Python runner elapsed was 1.439702 seconds. These are engineering
fixture resources, not solver performance estimates. A failed early run
exposed the adapter's temporary-span iterator bug; after that was fixed, a
common rescore exposed that the bivariate model's `expression` already
represents the entire quotient. The adapter now uses that owned expression.
Those corrections were confined to the harness. Two subsequent malformed
adapter assertions (treating a complete 2-D grid as unsupported, and assuming
`fitness()` returned a wrapper) were also fixed. No library source changed.

Final adapter compile used `g++ -std=c++20 -O2 -DNDEBUG -fno-fast-math
-ffp-contract=off -pthread`; compilation is separately measured, around one
minute wall/59 seconds user CPU per complete compile on this host. The first
failed compile was a harness accessor typo. The qualification run itself was
well below the 600 CPU / 1,200 elapsed seconds engineering execution limits.
No RSS instrument was added to the adapter; native estimate counters are
preserved when supplied. This is not a memory guarantee. The separable result
now preserves its detected additive/multiplicative hypothesis in
`native_detail`, rather than requiring it to be inferred from the expression.

## Architecture assessment and recommendation

Today there is no shared portfolio control plane. Solvers accept different
types (shared `RegressionProblem`, span of rational observations, vector rows
plus grammars), return different success/refusal and work structures, and
some APIs expose cooperative cancellation while others are bounded synchronous
calls without cancellation. Candidate acceptance can be highly specialized
(including exact 128-row residual gates), so a generic dispatcher cannot
assume any API will return a candidate. Native work counters represent
different logical operations. `InitialExpressionProvider` is a useful
evolution-seeding seam but does not budget or arbitrate independent solvers.
There is no shared feature/prediction cache either: quadratic QR builds its
design internally, the rational fitters build their family-specific designs,
pair/composition solvers build their fixed feature pools, and separability
constructs only a grid index before its component search. The adapter can
share immutable training bytes and cache the common rescore of an identical
returned representation within one portfolio call, but sharing prediction
columns across existing solvers would need a new cache contract, accounting,
and a strict evaluator-key/grammar design. Reuse should be measured before
adding that memory and semantic surface.

The first selection strategy should be **deterministic metadata eligibility
plus conservative training diagnostics**, not a trained router. Dimensions,
row count, objective and grid shape safely determine which exact APIs are even
callable. Then cheap rank/condition and residual checks can order eligible
attempts. These signals can route effort but do not prove an equation family:
an approximation can have a small training residual and a true structure can
look rank-deficient on one sample. Keep the GA reserve for ambiguous cases.

Ranked research options:

1. **Capability gates plus cheap deterministic screens.** Most interpretable
   and low cost; reuses existing QR/rank/residual and the complete-grid
   separability detector. It can avoid futile calls and gives auditable
   abstention. Main risk is false-negative routing from conditioning/range and
   false-positive family inference from finite noisy data.
2. **Fixed specialist portfolio with a protected GA reserve.** Best controlled
   reference for estimating complementarity; simple and robust, but fixed
   reservations waste time on easy/refused cases and specialist gates may
   return nothing.
3. **Progress-driven adaptive routing/reuse.** Potentially best efficiency:
   route using native refusal/rank state and the marginal improvement per CPU
   while keeping all choices training-only. Harder because APIs are not
   resumable and cancellation/time accounting differs; comparisons must charge
   a whole call, preserve valid incumbents, and protect a GA reserve. Do not
   begin with learned/meta-selection.

The recommended first research action is the revised 24-dataset, six-family
Phase 3A pilot in `PROTOCOL.md`. Its independent invocations are 24 quadratic,
24 pair, 24 composition, and 48 evolutionary (two nested seeds per dataset),
for 120 calls. At a six-second process-CPU cap, the target allowance is 720
CPU-seconds. With the existing three-second supervisor CPU allowance per call,
the minimum search-stage reservation is 1,080 CPU-seconds before runner
coordination, compilation, preflight, verification, scoring, aggregation or
retries. At a 15-second target wall cap plus three-second supervisor allowance,
the simple wall reservation is 2,160 seconds before other stages. These are
prospective arithmetic, not an activated reservation. The larger confirmation
must be budgeted separately after the feasibility pilot; the previous
four-arm/1,152-second estimate is superseded.

Do not proceed to an automatic portfolio if it fails to beat fixed-order
recycling, if per-call startup/screening costs erase its savings, if benefit is
limited to one known template, if noise/rank/domain boundaries route
unreliably, or if there is no common, auditable CPU/cancellation contract. A
positive result only on covered exact templates suggests narrow explicit
dispatch. If deterministic specialists add no useful unique outcomes, move
effort to higher-order structure search. If the right structure is generated
but not accurately parameterized, prioritize coefficient identification.

## Independent review and limitations

No external independent reviewer was assigned in this local investigation. I
performed a source-level review of the adapter against each called signature
and used common rescoring and round-trip tests as independent behavioral
checks. Those checks found and corrected the bivariate quotient mishandling.
The resulting harness is small, but this is not a separate sign-off. Before
using it for the pilot, have a fresh read-only reviewer inspect adapter data
binding, rational expression export, resource boundaries and the prospective
protocol; keep using the repository process-tree runner. The original
qualification had no cancellation fixture; the correction adds pre-requested
cooperative cancellation controls for pair and composition, but not a
mid-computation stop. It still has no weighted/non-MSE problem, real assessment
file or cross-platform check. It verifies contract surfaces, not scientific
complementarity.

`python3 scripts/check_hygiene.py --workspace` was also attempted from the
primary repository. It exited nonzero because the shared workspace already
contains unclassified sibling worktrees/output, unexpected root entries, and
older source-tree `__pycache__` outputs. No such entries were removed or
relocated. A `__pycache__` created in this owned task directory by an early
test was removed. Subsequent Python cache output is confined to ignored
`build/`.

As a planning estimate, producing the 24-case supervised pilot and its
reproducible, independently reviewed score package is about 2–3 engineer-days
using these adapters and the existing runner. A future general opt-in
production portfolio API is likely 5–8 engineer-days because the independent
solvers have different input/status/work/cancellation contracts; this is not a
request to build that API as part of this phase.

## Review correction and current engineering qualification

The prior adapter and qualification record are retained unchanged at
`results/qualification.jsonl`. This correction addresses the independent
review findings: the old adapter echoed a caller-supplied digest without
parent-side comparison to the exact staged bytes, accepted seeds outside the
intended uint32 domain, allowed unknown modes to fall through, and exposed a
single ambiguous success bit. The corrected CLI uses strict whole-token
`from_chars` uint32 parsing, an explicit mode allowlist, complete effective
configuration JSON, and distinct eligibility, attempted/completed,
native-admission, candidate-returned, common-rescore, serialization,
resource, and failure fields. Candidate presence is not mathematical
recovery.

The corrected parent-side qualification binds the expected artifact identity
to the bytes passed on stdin and checks that digest, byte count and complete
delivery against the bounded-run result and adapter output. It binds the
scheduled run, solver, fixture, seed, row/dimension counts, complete effective
configuration, configuration label, command, output bytes and limits. Negative
controls reject `NOT_THE_SHA256`, a well-formed wrong digest, altered staged
bytes, stale run ID, wrong seed, wrong solver, wrong effective configuration,
wrong configuration ID, uint32 overflow (`4294967303`), trailing seed junk,
negative seed, and a mode typo. This disposable qualification wrapper's
receipt is not itself a ledger-authenticated scientific receipt; scientific
execution must use the existing manifest/runner/ledger verifier path. Stale or
malformed outputs are evidence/infrastructure dispositions, not mathematical
misses.

The corrected prospective protocol removes B1/B2/C operational routing and
budget recycling from Phase 3A. Those ideas are explicitly deferred to Phase
3B. It specifies 24 independently generated clean datasets, six structures,
the common 3-variable/128-row grammar and limits, and 120 independent solver
invocations. The two GA seeds are nested repetitions. Historical exponential
argument and trigonometric-product equations are treated as mathematical
support targets for the current composition dictionary; the triple-variable
argument remains the unsupported transfer control. `target_contracts.cpp`
constructs all six exact operation trees and verifies actual grammar, depth,
node and literal limits before a pilot protocol can proceed. It does not
assert solver recovery. Coefficient/input seeds and artifact digests must be
frozen in a later prospective manifest before execution; no pilot rows were
generated or assessed in this correction.

| Target family (four datasets each) | Quadratic | Pair | Composition | Evolution seeds | Calls/family |
|---|---:|---:|---:|---:|---:|
| Quadratic polynomial | 4 | 4 | 4 | 8 | 20 |
| Nonlinear pair | 4 | 4 | 4 | 8 | 20 |
| Supported composition | 4 | 4 | 4 | 8 | 20 |
| Three-variable exponential argument | 4 | 4 | 4 | 8 | 20 |
| Trigonometric product plus linear term | 4 | 4 | 4 | 8 | 20 |
| Higher-order transfer | 4 | 4 | 4 | 8 | 20 |
| **Total** | **24** | **24** | **24** | **48** | **120** |

All three deterministic specialists are eligible on all 24 common 3-variable,
128-row inputs by their shape/objective bounds. Eligibility does not imply the
target lies in that solver's mathematical dictionary or that its native
admission test will return a model. Evolution is run twice per dataset with
independent predeclared seeds. The table counts scheduled calls, not successful
returns.

Fitting calibration uses a bounded explicit comparator (population 32, at
most 80 generation attempts, 2,048 candidate evaluations, 2,000 training-loss
attempts, coordinate fitting every fourth committed generation, constants in
[-2,2], 24 loss attempts / 4 sweeps / 256 proposals per fit, final refinement
off). Three engineering-only calls returned candidates in 0.192, 0.182 and
0.218 process-tree CPU seconds (0.280, 0.268 and 0.317 wall seconds), with
fitting counters nonzero. They stopped at their configured training-loss
budget. These fixtures show the chosen bounded configuration fits well inside
six seconds on this machine; they are not target-family recovery evidence or
a timing guarantee on other hosts.

The corrected qualification output has 46 JSONL records and accounts for 60
bounded invocations. It records 10.935109 seconds of target process-tree CPU,
7.884426 seconds of isolated supervisor CPU lower bound, 3.431839 seconds
coordinator process CPU, and 15.626624 seconds wall time; the summed lower
bound is 22.251374 CPU seconds. The record is preserved at
`results/corrected-qualification.jsonl` (SHA-256
`0e83e8006dd672003d67a6cb44582f5f50e1166874e9d76c7c28777f0126356a`). The
original `results/qualification.jsonl` remains unchanged (SHA-256
`919eadb0c4d2d4ed310e84e993b76134476faf14a49b1fe12cea2a3f55b7cced`). Maximum
configured per-process address space was 512 MiB. Sampled process-group RSS is
an observation, not a hard aggregate memory limit. Fixture execution is
within the 600 CPU / 1,200 elapsed seconds allowance; the final adapter compile
was 60.810 seconds wall, separately accounted. Existing production defaults
remain unchanged.

The qualification distinguishes missing and malformed output, child CPU
timeout, wall timeout, per-process `RLIMIT_AS` allocation refusal, invalid
common-domain rescore, native budget refusal, cooperative pre-requested
cancellation controls, unsupported shape, and training/assessment stage
association. The filesystem control proves the assessment artifact is not
passed in stdin, argv, environment or working-directory identity; it is not an
OS sandbox. A real campaign must omit assessment artifacts from the execution
stage manifest and dependencies, and must not invoke its assessor until the
candidate/selection artifact is locked. No concurrent adapter-call test is
included because the prospective adapter stage runs serially; thread safety is
not claimed by this qualification.

This corrected engineering artifact is ready for fresh independent review.
It is not a frozen/activated scientific protocol, and the 24-dataset pilot
must not run until that review and full resource-stage reconciliation pass.

## Draft PR #149 follow-up review correction

The earlier adapter checked the receipt's stdout hash, but did not check that
the dictionary subsequently consumed by the verifier was still the dictionary
parsed from those bytes. The follow-up now reparses the original captured
stdout, requires exact parsed-object equality, verifies the receipt hash against
those same bytes, and then checks schedule identity. Qualification mutates each
exported field independently, including expression, common training MSE, native
status, native work counters and configuration/identity/runner fields; every
mutation is rejected at the stdout binding step.

Positive qualification now requires a completed runner, exit status zero,
complete stdin delivery, and no timeout, CPU-limit or address-space-limit
signal. A real shell wrapper that runs the actual adapter, emits its valid JSON,
and exits 9 is exercised against defaults inspection, the invalid-domain
rescore probe and both calls in a deterministic-repeat pair; all are rejected.
A second wrapper emits valid JSON then times out and is also rejected.
Receipt-level negative controls separately cover nonzero exit, runner failure,
CPU and memory limits, timeout and incomplete stdin. The assessment-association
control first verifies the actual stdout/receipt/training association, then
changes only the expected training digest to the assessment digest and requires
the specific staged-training-digest mismatch.

The `evolution/cancelled` CLI mode is now rejected as unsupported: a stop
requested before `symbolicRegression()` enters its serial scope is cleared, so
the old mode did not demonstrate cancellation. Nonlinear pair and composition
retain their real cooperative cancellation controls, and their output
description now states that the execution context is stopped before fitting
starts. Defaults inspection reports eligible, not attempted, and `failure_class`
`none`; it no longer looks like an eligibility refusal. Expression-limit
configuration output names the actual `max_arithmetic_operations` field.

The exact clean-build commands are in `REPRODUCE.md`. The first run after the
stdout/runner correction compiled the strict-FP adapter in 60.824 seconds
(59.483 user, 1.062 system); `target-contracts` compiled in 6.782 seconds
(6.445 user, 0.306 system). All six declared equation trees passed 27
finite-domain probes each. That run passed with 89 JSONL records and 98
bounded invocations; its accounting and calibration numbers are retained as
intermediate evidence below and superseded by the final accounting-check run.

The first successful follow-up output (before two comment/identifier-only
clarifications) is `results/review-followup-qualification-20270101.jsonl`
(SHA-256 `2473361808fbaa7c6a10065b5e0c73aa883f68425e31da2e07d82b1d082e058e`).
It is retained. The second pre-accounting-review output is
`results/review-followup-qualification-final-20270101.jsonl` (SHA-256
`84b55f6bacba411ee926173485d160e6d8d5a38f49b6464a07165a21baa89de7`). It
contains 89 qualification records and 98 bounded invocations, including 31
independent parsed-export-field mutations, four valid-JSON/exit-9
wrapper rejections, one valid-JSON timeout rejection, and receipt controls for
nonzero exit, CPU limit, memory limit, timeout, incomplete stdin and runner
failure. The assessment association positive control passes with the actual
captured stdout; changing only its expected training digest to the assessment
digest is rejected specifically as a staged-training digest mismatch. The
successful defaults inspection has `failure_class=none`, `eligible=true`, and
`attempted=false`. Evolution's unsupported pre-requested-cancellation mode is
rejected by the CLI; pair/composition descriptions agree with their cooperative
pre-requested-stop controls.

Both earlier files remain unchanged:
`results/qualification.jsonl` SHA-256
`919eadb0c4d2d4ed310e84e993b76134476faf14a49b1fe12cea2a3f55b7cced`, and
`results/corrected-qualification.jsonl` SHA-256
`0e83e8006dd672003d67a6cb44582f5f50e1166874e9d76c7c28777f0126356a`. An
initial follow-up attempt stopped at the exit-9 test because the runner labels
that result `nonzero_exit` rather than `completed`; the assertion was corrected
to the observed runner contract and the complete suite then passed. That
incomplete attempt wrote no result artifact. A subsequent independent review
found that the verifier accepted missing process-tree CPU and elapsed receipt
values; this was a concrete incomplete-execution defect, not merely a
documentation issue. The corrected verifier and added regressions are reported
next.

## Final timing-accounting qualification

`verify_binding()` now requires process-tree CPU, supervisor CPU lower-bound,
and elapsed seconds in every positive runner receipt. Each value must be a
finite, nonnegative JSON number (booleans are not accepted as numbers). Seven
negative controls reseal receipts with missing and invalid values: absent,
negative and non-finite process-tree CPU; absent and negative supervisor CPU;
and absent and infinite elapsed time. All are rejected for the specific
accounting field. Since every positive mode uses this common binding path, the
rule covers defaults inspection, the rescore probe and deterministic repeats.

The exact-source run after this correction again compiled from a new empty
build directory: adapter 60.936 seconds elapsed (59.507 user, 1.165 system),
target contracts 6.724 elapsed (6.296 user, 0.397 system). Six equation-tree
contracts again passed 27 finite-domain probes each. The complete suite passed
with 96 JSONL records and 98 bounded invocations. Its accounting is 16.480535
seconds target process-tree CPU, 12.674737 supervisor CPU lower bound, 5.990446
coordinator process CPU, and 24.475644 elapsed; summed accounted CPU lower
bound is 35.145718 seconds. The fitting calibration remains under six seconds
per call (quadratic 0.191847, pair 0.179067, composition 0.217111 process CPU
seconds). The intermediate accounting artifact is
`results/review-followup-qualification-accounting-20270101.jsonl`, SHA-256
`f4da98f1f33d5c007ccc7b7813c32522f1468fafcda859958e4ecf007290d347`.
The final runner-disposition qualification and its independent review follow.
No scientific pilot was run.

## Final runner-disposition qualification and review

Timeout, CPU-limit, and memory-limit receipt flags must be present and
explicitly `false`; missing flags cannot be mistaken for successful execution.
The final suite has nine runner-disposition controls (including the three
missing-flag cases) and seven timing/accounting controls. It again passed from
a clean build: adapter compilation took 62.635 seconds elapsed (61.041 user,
1.289 system), and target-contract compilation took 6.933 seconds elapsed
(6.527 user, 0.374 system). The six tree contracts passed their 27 probes each.
The final JSONL has 99 records across 98 bounded invocations. Process-tree CPU
was 16.779815 seconds, supervisor CPU lower bound 12.974671 seconds, coordinator
process CPU 5.300620 seconds, and elapsed time 24.761038 seconds; summed
accounted CPU lower bound is 35.055106 seconds. Fitting calibration process CPU
was 0.194183, 0.182095, and 0.218562 seconds for quadratic, pair, and composition.
The final evidence is
`results/review-followup-qualification-complete-20270101.jsonl`, SHA-256
`0066dc7962b3a6eba7d84ce6841cc4776bc8f58c5b41e4632cc3d6d3b63e3f9f`.

A fresh independent read-only review of the final delta checked the timing
gate, mutation/runner/association regressions, cancellation and diagnostic
semantics, the reproduction command, the complete five-file diff, and the final
artifact binding. It returned READY with no remaining findings. No scientific
pilot was run.
