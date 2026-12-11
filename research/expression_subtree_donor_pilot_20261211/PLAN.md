# Subtree donor archive development pilot

Status: execution authorized for the frozen bounded campaign. This is a
development pilot on the two previously inspected missed laws; held-out rows
and tasks are not new independent evidence about generalization. Search outcomes
and charges are recorded separately in the results evidence PR.

## Change under review

Add `SymbolicRegressionConfig::subtreeDonorArchive`, default `false`. The opt-in
policy reuses the existing postfix `expressionSubtree`, complete-tree
`replaceExpressionSubtree`, grammar validation, shared generation publication,
fitting, and training-loss accounting. The output-only `EquationArchive` is not
used as a live pool: it stores completed equations for post-run Pareto reporting
and is deliberately disconnected from variation.

An archive record is exactly one rooted, operator-bearing subtree copied from a
finite-valid candidate in a successfully committed population. It has 2–12
nodes, respects the current grammar and expression limits, and keeps its variable
indices. Each record stores its source parent identity, faithful parent equation,
the parent's full-model training MSE, committed generation, source root, donor ID,
and the subtree equation. The stored score is the **source parent's** MSE. No
standalone subtree prediction, fitness, or held-out information is computed.
Therefore a component whose predictions are poor by itself can remain available
when it is part of a useful scored parent. Donors are never ranked by their own
fitness.

Frozen policy: capacity 128; insertion after each successful committed generation
(including generation 0), scanning valid population members in committed order
and their subtree roots in postfix order; exact faithful-text deduplication keeps
the oldest entry and does not refresh its position; FIFO eviction removes the
oldest unique entry before insertion at capacity. A crossover first passes the
existing crossover-rate draw. If the archive is nonempty, it makes one donor
choice with probability 0.25. It samples a recipient side uniformly, a recipient
root uniformly, and a donor uniformly from current records. There is at most one
donor proposal per call. A fully legal replacement emits one donor child and
keeps the other parent unchanged; it then returns to the ordinary population
path. An illegal replacement is counted and the existing all-or-nothing parent
crossover proposal loop runs unchanged. An empty archive consumes no donor RNG
draw and falls through to ordinary crossover. Complete destination node/depth/
operation limits and grammar validation apply before acceptance.

Donor timing is after the existing crossover-rate draw succeeds and before
ordinary parent crossover is attempted. If the donor proposal is empty, the
ordinary parent crossover proceeds at that point.

Both configurations keep the same search settings, expression grammar, fitting,
seeds, and maximum evaluation/loss-work caps. The baseline has the archive flag
off. The treatment has it on. The archive's donor candidate is evaluated/fitted
as a whole expression through normal generation publication. Its training-loss
attempts and rows are charged by the existing objective; there is no separate
donor fitness evaluation. Archive traversal, deduplication, eviction, and trace
serialization have explicit counters where countable and are also inside the
worker's metered CPU and wall limits.

Candidate IDs are monotonically assigned within a run. A JSONL lineage records
archive provenance, donor proposals, pre-fit equation, post-fit scored equation
and training MSE/status, successful generation commitment, and final selected
candidate. A donor child is evidenced as scored/committed only when those records
share the same ID. The bounded in-memory/JSONL trace admits at most 200,000
events and 12 MiB; excess records are counted as dropped and limit any absence
claim. Both arms enable the same trace path. Line writes are flushed during the
search; their execution cost is inside the worker cap.

## Frozen tasks and inputs

Task order and seeds are fixed:

1. `feynman_I_13_12`, seeds `202612061`, `202612062`, `202612063`;
2. `feynman_I_12_11`, the same three seeds.

For each task and seed, run baseline then subtree-donor opt-in. The 12 run IDs
are `<task>-<seed>-baseline` and `<task>-<seed>-subtree-donor`. Each pair uses
the same seed, training CSV, runtime, and budgets. All scheduled failures and
timeouts remain outcomes; no retries, substitutions, or imputation.

Inputs are the archived PMLB split already used by the PySR deadline screen and
Genetik successor. Search receives only 512 training rows with anonymous
`x0`–`x4` columns. The 2,048 disjoint held-out rows are withheld until both
training winners for all six pairs are frozen. Exact-law checks use the frozen
references and original source-divisor rules on `[1,5]^5`:

* I.13.12: `x4*x0*x1*(1/x3 - 1/x2)`;
* I.12.11: `x0*(x1 + x2*x3*sin(x4))`.

Training CSV SHA-256 values are `331ae70e57d60c7cceab85aa513cb5bdb3c0d977354ccf08e4394a1d122ed321`
(I.13.12) and `761f4651782df6be33a305d406eaa4c18b8a9d2d3fa61a8704388451d44819eb`
(I.12.11). Held-out hashes are `5fee8d10a77558cb07c1ba567369c7aa62e1af80ad755def8271ec0cb9b421f6`
and `46bf3cd4cca579214b99e937f0e7bbe8477d0475f32d932ab348f36b20328227`,
respectively. These hashes match the frozen PR #118 input inventory.

## Search configuration and outcomes

Reuse the archived #114 ordinary Genetik configuration and pinned source, changing
only the reviewed donor-archive flag. Public `symbolicRegression` entry point;
population 128; elites 2; crossover 0.9; mutation 0.35; operators `+,-,*,/,sin`;
continuous literals uniform on `[-8,8)`; 25-node and depth-8 expression limits;
ordinary serial Levenberg–Marquardt fitting with the archived 64-evaluation,
64-Jacobian, 64-fit-loss, 32-sweep, 2,048-proposal and `1e-24` loss-tolerance
settings; ordinary PredictionLoss/best-seen selection. No Pareto selector,
initializer, task-specific grammar, or target lookup. Candidate-call and training
loss limits remain the archived effectively unbounded integer caps; the outer
resource caps below bind execution. The code/source base for #114 is
`a877a41b9ec34dc8c2e8d7509f2283c1545a569f`. The reviewed opt-in
implementation is pinned to `fa0de4bb396bbf113dd1f160a91293baca554997`;
the bounded package binds this source revision and its compiled executable.

For each of the six pairs report both arm winners, expression sizes, finite
continuous held-out NRMSE (`sqrt(MSE)/max(1, training-target RMS)`), and paired
change. Numerical recovery is NRMSE `<= 1e-6`. Exact discovery is separately
proved only when a captured pre-fit or post-fit expression is algebraically
equivalent to the frozen law and its original divisors are valid on the declared
domain. A dropped or unavailable trace tail makes absence unknown. Report every
paired held-out gain, tie, and loss; do not merge numerical and symbolic claims.

## Frozen decision rule

Keep production default all-or-nothing. The development result supports a
separately reviewed follow-up only if all three conditions hold:

1. Opt-in exact discovery is proved in at least 2 of 3 seeds for **each** law.
2. Opt-in numerical recovery is achieved in at least 2 of 3 seeds for **each**
   law.
3. Across the six paired runs, opt-in gains at least two net numerical recoveries
   over baseline, and its recovery count decreases on neither law.

Otherwise retain default behavior and make no production recommendation from this
small retrospective screen. Report continuous held-out error and paired gains/
losses even when any threshold is unavailable because of failed runs.

## Gate accounting and maximum requested cost

The normal bounded-program gate's reservation is `worker CPU cap + supervisor
CPU allowance` and `worker wall cap + fixed 3-second supervisor wall allowance`.
There is **no additional 3-second CPU gate charge**. Do not count the supervisor
allowances twice. Search worker CPU is capped at 104 seconds, supervisor CPU at
8 seconds, worker elapsed at 117 seconds from launch, and supervisor wall at 3
seconds: each search has a 120-second startup-inclusive outer elapsed limit and
112 CPU-seconds of reserved worker-plus-supervisor capacity.

| Work | Invocations | Worker CPU each / total | Supervisor CPU allowance total | Worker wall each / total | Fixed wall allowance total | Reserved CPU / elapsed |
|---|---:|---:|---:|---:|---:|---:|
| Full-window synthetic qualification | 1 | 104 / 104 | 8 | 117 / 117 | 3 | 112 / 120 |
| Paired target search | 12 | 104 / 1,248 | 96 | 117 / 1,404 | 36 | 1,344 / 1,440 |
| Verifier | 1 | 15 / 15 | 3 | 20 / 20 | 3 | 18 / 23 |
| Numerical scorer, persist all 12 winners before symbolic work | 1 | 5 / 5 | 3 | 30 / 30 | 3 | 8 / 33 |
| Bounded symbolic assessor | 1 | 160 / 160 | 3 | 200 / 200 | 3 | 163 / 203 |
| Aggregator | 1 | 3 / 3 | 3 | 10 / 10 | 3 | 6 / 13 |
| **Gate reservations** | **17** | **1,535** | **116** | **1,781** | **51** | **1,651 / 1,832** |
| Package preparation and compiler preflight, charged separately | — | **≤132** | — | **≤170** | — | **≤132 / ≤170** |
| One-time orchestration allowance | — | **8** | — | **8** | — | **8 / 8** |
| **Combined maximum** | **17** | — | — | — | — | **1,791 CPU / 2,010 elapsed seconds** |
| **Authorized cumulative ceiling** | **17** | — | — | — | — | **1,791 CPU / 2,010 elapsed seconds** |

The normal gate reserves worker CPU plus supervisor CPU allowance, and worker
elapsed plus the fixed supervisor wall allowance exactly once. Package setup is
charged outside the invocation ledger but inside the cumulative ceiling; its
conservative bound includes the measured compiler attempts and initial package
copy. The combined reserved maximum equals the authorized ceiling; execution stops at those prospective caps.

Assessment is deliberately staged: the numerical scorer writes all 12
training-frozen arm selections (two configurations for each of six task/seed
pairs) to its durable output first; the separately bounded symbolic assessor
then checks captured expressions and checkpoints
comparisons; aggregation consumes both completed outputs. All 17 invocations,
the 132/170 setup bound, the 8/8 orchestration allowance, captures, traces, and
archive maintenance fit within the authorized ceiling. The scorer budget is
five worker CPU-seconds and 30 worker wall-seconds for 12 saved equations; held-
out values are read only in that stage after export verification. Symbolic
checks are independently capped at 160 worker CPU-seconds and 200 worker wall-
seconds; unfinished checks remain unresolved. These are ceilings, not predicted
actual charges. Synthetic qualification and focused local tests are not target
searches. The execution package and target outcomes are maintained separately from this implementation PR.


The bounded execution package additionally uses one frozen synthetic run with
512 distinct five-input rows and target `y=x0`; all five input columns vary and
the exact terminal makes this a short end-to-end admission-path check. Its CSV
SHA-256 and the package manifest/protocol digests are recorded in the machine
freeze and the results evidence package. The search dispatcher reads only its
training-side run map. Target formulas and held-out paths reside in the separate
assessment plan imported only by assessment stages.

## Synthetic qualification fixture

`fixtures/generate_qualification.py` deterministically writes nine training rows
with `x0=-2,-1.5,…,2` and `y=x0^2+2*x0+1.25`, plus eight disjoint held-out rows;
its source and CSV hashes are recorded in `fixtures/FIXTURES.SHA256`. The normal
CLI assesses held-out values only after freezing its winner. The focused public-API contract additionally
qualifies one normal `symbolicRegression` run using the fixed initial expression
provider, the same coordinate fitting/scoring/publication path, and stable
candidate IDs. It must observe at least one donor child that is fitted/scored
and committed. The fixture is a reproducible data definition; no target rows
or target held-out data are consulted during qualification.
