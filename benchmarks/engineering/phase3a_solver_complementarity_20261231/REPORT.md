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

The `qualify.py` suite made 21 records. Positive known controls: quadratic,
pair, composition, univariate rational, bivariate rational, separable detector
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

The recommended first research action is the 24-case, six-family pilot in
`PROTOCOL.md`, with common adapters and a fixed six-second aggregate CPU cap.
It estimates whether specialization adds unique strict hits and whether
training-only routing can be defined without peeking. If it passes feasibility,
freeze a larger 20-dataset/family confirmation; the 24-case pilot cannot prove
statistical efficacy. Estimated pilot ceiling is 24 datasets × 2 search seeds
× 4 arms × 6 CPU seconds = 1,152 process-CPU seconds, plus roughly 60 seconds
compiler CPU and a small scoring/audit allowance. Serial worst-case elapsed is
about 20–25 minutes. Expected workers should stay below 512 MiB RSS, but this
must be measured in the prospective harness and enforced per child rather than
assumed from API workspace estimates. The larger confirmation at 8 families,
20 datasets each, 2 seeds and the same four arm caps has a 7,680 process-CPU
second ceiling plus preparation/analysis.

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
protocol; add a CPU-tree/RSS supervisor if the existing runner cannot provide
one. The current qualification has no fixtures for cancellation requests on
the two cancellation-aware APIs, no weighted/non-MSE problems, no separate
assessment files, and no cross-platform check. It verifies contract surfaces,
not scientific complementarity.

`python3 scripts/check_hygiene.py --workspace` was also attempted from the
primary repository. It exited nonzero because the shared workspace already
contains unclassified sibling worktrees/output, unexpected root entries, and
older source-tree `__pycache__` outputs. No such entries were removed or
relocated. The owned task worktree contains only the seven staged engineering
files and generated build output under its ignored `build/` directory.

As a planning estimate, producing the 24-case supervised pilot and its
reproducible, reviewed score package is about 2–3 engineer-days using these
adapters and the existing runner. A future general opt-in production portfolio
API is likely 5–8 engineer-days because the independent solvers have different
input/status/work/cancellation contracts; this estimate is not a request to
build that API as part of this phase.
