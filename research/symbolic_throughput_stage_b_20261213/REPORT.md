# Stage B symbolic-regression throughput: evidence reconciliation and build audit

**Disposition:** the 20 newly admitted invocations completed and the raw canonical ledger and adapted offline evidence audit replay successfully. The outer coordinator remains blocked because its post-run verifier expected a different package/run-ID shape. The independent evidence reviewer reached `ready`; it retained a medium finding on the variation diagnostic, which is excluded from all claims below. No new experiments were run for this report.

## Provenance and reproducibility

- Audited repository revision: `80bebe49d225c135e86b329befc9b5cfe8ce455d`.
- Frozen protocol SHA-256: `80e85b25ce8acea922804a94e562639152e856e0c4ff2d48616a2772edc9301c`.
- Search/profile source commit: `b0870952d5bf55f90b11585851592aa8a2b547c9`; it is a research revision not an ancestor of the audited `origin/main`. Its measurement-only source files and their SHA-256 values are under [`source/`](source/). The production build audit below is independently based on `origin/main`; no production source changed.
- Canonical process ledger: 46 events, 22 lifetime reservations (2 retained from the predecessor and 20 new), 20/20 new invocations completed, no pending reservation; terminal head `ae832e675d20f165e50d6358ad330ac1909b098fddf082f657d8ffc682a89f99`.
- The new 20 event charges total 134.942200 CPU seconds and 137.534889 wall seconds. Lifetime charged totals including predecessor history are 199.401908 CPU seconds and 202.761628 wall seconds. Those are authorization charges (including supervisor reservations), not measured process CPU.
- The public evidence capsule contains path-free copies of the 20 outputs, receipt summaries and original file digests. Private-path-bearing raw receipts and canonical ledger payloads remain in the retained research archive. Full raw replay therefore uses that archive; the capsule verifier independently checks its published contents.

From the Genetik checkout, with the retained study data beside it:

```sh
python3 -B research/symbolic_throughput_stage_b_20261213/verify_evidence.py
python3 -B research/symbolic_throughput_stage_b_20261213/verify_evidence.py \
  --study-root ../Genetik-data/research-runs/symbolic-throughput-stage-b-20261213 \
  --source-dir out/worktrees/symbolic-throughput-config-fix-20261213/research/symbolic_throughput_stage_b_20261213 \
  --repo-root .
```

The second command replays all 20 exact raw receipts through the corrected offline checker and invokes the gate's read-only ledger verification functions; it does not reserve a run, take a lock, or write to the historical archive. It requires the retained raw archive, its source worktree and canonical ledger. No benchmark, build, search, fitting run or solver call is performed by either command.

For the PR #128 evidence-verification correction, local qualification also ran `python3 -B research/symbolic_throughput_stage_b_20261213/test_verify_evidence.py` (3 read-only tests passed), `python3 -B research/symbolic_throughput_stage_b_20261213/test_verify_evidence_disposable.py` (3 filesystem integration tests passed on disposable capsule copies), the public verifier, the full retained-archive replay above, `python3 -B scripts/check_evidence.py` (`2852 entries checked, 0 issues`), `python3 -B scripts/check_hygiene.py` (`Repository hygiene passed`) and `git diff --check` (pass). The read-only test command is suitable for the independent reviewer sandbox; the separate disposable-copy suite was run in the developer qualification environment because the reviewer sandbox forbids all filesystem writes, including temporary directories. The independent reviewer executed the read-only suite and recomputed the reported metrics.

The adapted offline checker keeps the original fixed-work, identity, candidate, loss-row, numerical, generation, compiler-pair, neutrality and CPU-reconciliation tests. The five representation mismatches are localized in the adapter: (1) exact constant bits are emitted as shortest-form hexadecimal, not always 16 padded digits; (2) crossover change counts refer to child changes, with up to two children per proposal; (3) the gate's status key is `returncode`; (4) zero-valued outcome categories are omitted from sparse maps; and (5) the one-shot correction amendment renamed the build invocation. The original verifier remains unchanged. The separate `unchanged_proposals` arithmetic underflows on all three seeds; no proposal-unchanged or operator-origin conclusion uses that field.

## Run blocks and structural-count reconciliation

Every arm used seeds 7101, 7102 and 7103. The six **optimized count-only runs** are `neutral-count-{seed}` and `throughput-o2-{seed}`: two repetitions of the same three-seed block. Each three-seed count-only block totals 1,152 candidate requests, 147,456 baseline-loss rows and 436,352 probe-loss rows; each seed has 384 candidate requests and all candidates commit across the three populations. Each per-seed result exactly matches its detailed `profile-o2-{seed}` result for the identity-sequence digest, committed-identity digest, candidate-outcome digest and run-local unique-B count.

| Seed | Unique B in either count-only block | Detailed O2 profile | Count-only/profile digests |
|---:|---:|---:|---|
| 7101 | 135 | 135 | Match |
| 7102 | 153 | 153 | Match |
| 7103 | 148 | 148 | Match |
| Sum of three run-local sets | **436** | **436** | Same three independent per-seed runs |

Thus the six count-only run observations sum to 872 *run-local* unique counts (436 in each repeated block); they do not represent 872 distinct mathematical structures. The detailed runs likewise sum to 436 run-local unique structures. No cross-seed deduplication was performed: identical structures across independent seeds are counted once in each seed. `count` mode records structural identities without full per-candidate timing; `full` mode records identities and detailed diagnostics; `off` mode does not produce usable structural identity counts. Count-only and full traces are trajectory-identical; count-only is the structural-throughput source. Detailed profiles are used only for CPU attribution.

Each seed evaluated 384 candidates: 128 at initialization (generation zero) and 128 in each of two evolutionary generations. All candidates in the detailed profiles were valid and reached the fixed work endpoint. Classification is pre-fitting and run-local; tuning constants do not create a new B structure.

| Pre-fit class / stage | Init observations | Evolution observations | Total observations | Candidate-exclusive CPU | Ordinary loss CPU | Fitting baseline-loss CPU | Fitting probe-loss CPU | Jacobian CPU | Fitting arithmetic residual CPU |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| First-seen B structure | 214 | 222 | 436 | 0.123445952 s | 0 (0 calls) | unavailable (timer emits 0) | 0.011964448 s | 0.083600992 s | 0.027880512 s |
| Known B, new exact A/constants | 28 | 197 | 225 | 0.031893184 s | 0 (0 calls) | unavailable (timer emits 0) | 0.003987616 s | 0.003992768 s | 0.023912800 s |
| Previously observed exact A | 142 | 349 | 491 | 0.039776576 s | 0 (0 calls) | unavailable (timer emits 0) | 0.007975776 s | 0.027820768 s | 0.003980032 s |
| Unclassified preparation | 0 | 0 | 0 | 0 s reported | n/a | n/a | n/a | n/a | 0 s reported |
| **Total classified** | **384** | **768** | **1,152** | **0.195115712 s** | **0 s** | **unavailable separately** | **0.023927840 s** | **0.115414528 s** | **0.055773344 s** |

The fitting baseline loss category consumed 1,152 calls and 147,456 training rows. The emitted baseline-loss CPU timers are zero; this does not establish zero cost. Baseline CPU is **unavailable as a separate measure** and cannot be separated from the enclosing fitting/candidate time with these outputs. Probe losses account for 3,409 calls and 436,352 rows. Total charged loss work is 4,561 calls and 583,808 rows. The LM reports 2,231 Jacobians, 4,284 objective evaluations, 1,513 accepted and 544 rejected steps, and 1,096,704 rows processed. The fitting arithmetic residual may contain work not separately timed as a baseline loss; do not treat these callback labels as a complete semantic split of LM internals.

`unclassified` preparation has no candidate observations. Per-class preparation residual timers emit zero at their granularity; this is not evidence that preparation allocations or copies cost literally zero. The first-seen category consumed 63.27% of candidate-exclusive CPU (0.123445952 / 0.195115712). For comparison, it is 47.22% of the internal C++ pre-serialization interval, 4.21% of the worker process-tree CPU lower bound, and 5.32% of gate target-process CPU. The target-process denominator is the bounded Python target and does not include all worker descendants; the tree is a sampled lower bound. The class attribution follows the candidate's original pre-fit identity for its whole evaluation; it does not mean every attributed instruction discovered a new structure.
### Initialization, recurrence and duplicate origins

Initialization contributed 214 first-seen structures, 28 new-A variants of already seen structures and 142 exact-A duplicates among its 384 candidate observations. Evolution contributed 222 first-seen structures, 197 known-B/new-A candidates and 349 exact-A duplicates among 768 observations. B novelty counted within each generation was 576 across the three seeds, compared with 436 structures first seen across each complete run: 140 generation-local rediscoveries occurred after a structure had already appeared earlier in that run.

The recorded `admission_A`, `admission_B` and `classes_ordered` vectors were independently streamed in deterministic admission order, in blocks of 128 per initialization/generation. Summing all three seeds gives:

| Candidate class | Initialization (generation 0) | Generation 1 | Generation 2 | All 3 blocks |
|---|---:|---:|---:|---:|
| First-seen B structure | 214 | 129 | 93 | 436 |
| Previously observed B, new exact A | 28 | 87 | 110 | 225 |
| Previously observed exact A | 142 | 168 | 181 | 491 |
| **Observations** | **384** | **384** | **384** | **1,152** |

Per-seed first-seen counts were 7101: **73, 39, 23**; 7102: **73, 46, 34**; and 7103: **68, 44, 36**, with each triple ordered initialization, generation 1, generation 2. Those sum to 135, 153 and 148 structures respectively. Each run-local B set equals its committed B set at the fixed endpoint. The union of the three run-local sets contains **381 distinct B keys** and their three-way intersection contains **17 B keys**. These are exact parameter-independent structural keys across these recorded runs, not algebraic or numerical-equivalence classes. Shared keys do not establish premature convergence or loss of equation-recovery potential.

The harness records identity and generation order, but it does not record a parent/operator source tag per candidate. Therefore it cannot reliably partition evolutionary duplicates among elite retention, mutation, crossover or repeated evaluation. The configuration retains two elites; this establishes that elite retention is enabled, not that every repeated identity came from an elite. Across generations, 336 evolutionary admission observations have an exact A identity found in the immediately preceding committed generation, and 528 share a B identity with that preceding generation. These are identity overlaps, **not operator-origin counts**. Initialization duplicates are directly evidenced as within-initialization repeats. Distinct starting expressions converged to identical fitted outputs in 45 recorded groups; this is convergence evidence, not algebraic equivalence.

## CPU reconciliation and instrumentation

All quantities below use the same three detailed O2 profile invocations but distinct scopes.

| Scope / category | CPU | Meaning |
|---|---:|---|
| Candidate-exclusive work | 0.195115712 s | Pre-fit classification retained through evaluation; stage table above |
| Candidate-inclusive timed work | 0.211048320 s | Includes candidate-local instrumentation; overlaps the instrumentation subset |
| Internal C++ search interval | 0.261448736 s | `CLOCK_PROCESS_CPUTIME_ID` through the point immediately before JSON output serialization |
| Pre-serialization exclusive residual | 0.002793312 s | Search interval CPU not assigned to the emitted exclusive timers |
| First-seen identity instrumentation | 0.011790784 s | Subset of instrumentation CPU, not an additive search category |
| Post-identity instrumentation | 0.007966464 s | Subset of instrumentation/candidate-inclusive work |
| All instrumented timer/helper CPU | 0.031705280 s | Diagnostic counter; subset of the internal interval, do not add again |
| Variation and selection | 0.019873472 s | Exclusive search interval timer |
| Population publication | 0.003983520 s | Exclusive search interval timer |
| Snapshot/observer | 0.003992864 s | Exclusive search interval timer |
| Gate target-process CPU | 2.322259 s | Sum of bounded Python target-process receipt CPU for these three calls |
| Worker process-tree CPU | 2.933687 s | Gate's sampled lower-bound process-tree field; broader than the internal C++ interval |
| Execution supervisor CPU | 0.521455 s | Separate supervisor receipt measure; not the canonical reserved charge |

Exclusive search components plus the measured 0.002793312-second residual reconcile to 0.261448736 seconds at the timer precision. The process-tree lower bound exceeds the C++ pre-serialization interval by 2.672238264 seconds. That difference includes work outside the C++ timer (process startup, wrapper orchestration, output generation/serialization and related process work); available records do not separate those components. The target-process, worker-tree and supervisor fields have different measurement scopes and must not be added as if they were interchangeable. Per-invocation canonical charges reserve supervisor allowance and are also not observed process CPU. Overall interactive analysis/coordinator CPU remains unknown; the outer driver stopped at its verifier mismatch, and the final coordinator disposition remains blocked despite successful raw verification and review.

### Instrumentation neutrality

All three seeds passed fixed-work neutrality. Full versus count preserved the complete trajectory. Count versus off preserved outcomes, counters, best result and final RNG; `off` has no structural trace. Mean internal CPU was 0.086172 s (full), 0.074169 s (count) and 0.067081 s (off). Mean target-process CPU was 0.776489 s, 0.763374 s and 0.746351 s respectively.

| Seed | Internal CPU full / count / off (s) | Target CPU full / count / off (s) |
|---:|---:|---:|
| 7101 | 0.083356 / 0.071355 / 0.063665 | 0.768864 / 0.746548 / 0.743088 |
| 7102 | 0.083615 / 0.071504 / 0.065877 | 0.759797 / 0.766789 / 0.749694 |
| 7103 | 0.091545 / 0.079649 / 0.071700 | 0.800807 / 0.776784 / 0.746272 |

Relative to `off`, full mode used 28.5% more mean internal CPU and 4.0% more mean target CPU; count mode used 10.6% more internal CPU and 2.3% more target CPU. Seed 7102 count target time was slightly above full/off, illustrating wrapper noise. With only three small runs these are measured overheads for this harness/workload, not universal correction factors. Detailed profiling was not used for headline throughput.

## Compiler comparison

Compiler: AArch64 GCC 13.3.0 (`aarch64-linux-gnu-g++-13`, SHA-256 `fc02363794280f404c6ca6f5da1c8fe469be902e9de140d35d8573bb3393f53b`). The paired executables used identical source, dependencies, inputs, seeds, strict floating-point options, public search entry point, fitting settings and fixed three-population work. Only `-O0` versus `-O2` changed; both retained `-std=c++20 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread`. Exact binary hashes: O0 `6907c909d7102ea743f5f23b7d7dfec5e146bdbd2fc31f0b5eeb04c836f59905`; O2 `fc59e4cced2054ed340b90479fe6e6efd71372bd40431f0f77928a73bc62088a`.

| Seed | Target-process CPU O0 → O2 | Target CPU speedup | Internal search CPU O0 → O2 | Internal speedup | Fitness bits, outcomes, committed identities, generations and RNG |
|---:|---:|---:|---:|---:|---|
| 7101 | 1.424797 → 0.758160 s | 1.879× | 0.751298 → 0.074293 s | 10.113× | Identical |
| 7102 | 1.470373 → 0.781245 s | 1.882× | 0.785375 → 0.071424 s | 10.996× | Identical |
| 7103 | 1.542670 → 0.763802 s | 2.020× | 0.856941 → 0.079069 s | 10.838× | Identical |

The mean target-process speedup is 1.927×; the sum-ratio is 1.927×. The internal search sum-ratio is 10.65×, but is not end-to-end throughput. The trajectory identity checks compared candidate outcome records, fitness bit patterns, committed exact/structural identity digests, generation outcomes/counters and RNG state. No first divergence was found in the fixed-work endpoints. Three short seeds do not prove universal cross-optimization identity.

### Paired structural throughput

The optimized and unoptimized throughput outputs report the same run-local unique evaluated and committed B structures for each seed. The rates below divide those counts by that arm's **target-process CPU** (the bounded target receipt measure) and by its **internal C++ pre-serialization process CPU**. The second denominator excludes output serialization and wrapper work. Each seed is one independent run; the count-only repetitions are not added as extra observations here.

| Seed | Arm | Unique evaluated B | Unique committed B | Per target-process CPU-second (evaluated / committed) | Per internal search CPU-second (evaluated / committed) |
|---:|---|---:|---:|---:|---:|
| 7101 | O0 | 135 | 135 | 94.8 / 94.8 | 179.7 / 179.7 |
| 7101 | O2 | 135 | 135 | 178.1 / 178.1 | 1,817.1 / 1,817.1 |
| 7102 | O0 | 153 | 153 | 104.1 / 104.1 | 194.8 / 194.8 |
| 7102 | O2 | 153 | 153 | 195.8 / 195.8 | 2,142.1 / 2,142.1 |
| 7103 | O0 | 148 | 148 | 95.9 / 95.9 | 172.7 / 172.7 |
| 7103 | O2 | 148 | 148 | 193.8 / 193.8 | 1,871.8 / 1,871.8 |

This metric is specific to the three-generation synthetic workload. It counts B keys reached/evaluated or committed, not mathematical equivalence classes. Evaluated equals committed in these fixed-work runs; the equality is an observed endpoint property, not a general guarantee.

## Defective diagnostic and coordinator disposition

The embedded checker assumed crossover changes could not exceed the number of crossover proposals and computed unchanged proposals as one possible changed child per proposal. The implementation increments changed children for up to two children; subtracting those counts from proposal count underflows unsigned arithmetic. It produced near-`UINT64_MAX` values for all three seeds. The corrected audit applies the source-defined two-child bound and reports derived unchanged *children* separately; it never uses the broken field. Proposal-level unchanged rates and mutation/crossover duplicate origins are excluded from this report.

The outer coordinator's post-run verifier expected the build run ID and output/package shape from the predecessor protocol. The one-shot correction amendment legitimately changed the build run ID and emitted sparse zero-class maps and the gate's `returncode` field. The initial checker exited on these schema assumptions after the scientific invocations had completed. The independent read-only reviewer replayed the active protocol and canonical ledger, raw receipt/output hashes, and the complete adapted offline audit. Its decision was `ready` with `inspected=true`; it explicitly retained the unchanged-proposal defect as a medium limitation. There was no retry of a scientific run. The outer coordinator task record was not rewritten and remains blocked.

## Review-requested CPU detail and timer granularity

The following rows use the three detailed optimized runs only. `Candidate CPU` is the sum of candidate-exclusive timers after subtracting instrumentation; its percentage is relative to the sum of candidate-exclusive timers. `Internal share` uses `process_cpu_seconds_pre_serialization`; `target share` uses the corresponding gate target-process CPU. The latter are scope comparisons, not additive partitions. Average CPU per observation is the class CPU divided by its pre-fit observation count.

| Seed | Class | Observations | Candidate-exclusive CPU (s) | Mean per observation (s) | Candidate CPU share | Internal search share | Target-process share |
|---:|---|---:|---:|---:|---:|---:|---:|
| 7101 | First-seen B | 135 | 0.027851008 | 0.000206304 | 53.83% | 33.31% | 3.58% |
| 7101 | Known B/new A | 91 | 0.007977504 | 0.000087665 | 15.42% | 9.54% | 1.02% |
| 7101 | Exact A duplicate | 158 | 0.015906400 | 0.000100673 | 30.75% | 19.02% | 2.04% |
| 7102 | First-seen B | 153 | 0.051732160 | 0.000338119 | 72.23% | 61.90% | 6.61% |
| 7102 | Known B/new A | 52 | 0.011942272 | 0.000229659 | 16.68% | 14.29% | 1.53% |
| 7102 | Exact A duplicate | 179 | 0.007942592 | 0.000044372 | 11.09% | 9.50% | 1.02% |
| 7103 | First-seen B | 148 | 0.043862784 | 0.000296370 | 61.12% | 46.53% | 5.76% |
| 7103 | Known B/new A | 82 | 0.011973408 | 0.000146017 | 16.68% | 12.70% | 1.57% |
| 7103 | Exact A duplicate | 154 | 0.015927584 | 0.000103426 | 22.19% | 16.90% | 2.09% |

Pooled across the detailed runs, first-seen B used 0.123445952 s across 436 observations (0.000283133 s/observation); known B/new A used 0.031893184 s across 225 (0.000141747 s/observation); exact A duplicates used 0.039776576 s across 491 (0.000081011 s/observation). Unclassified-preparation timers emitted 0.0 s and no candidate observations. That emitted zero is not proof of zero preparation cost. Candidate-exclusive CPU pooled shares were 63.27%, 16.35% and 20.39% respectively.

If all exact-duplicate candidate-exclusive CPU were eliminated at zero cache lookup, invalidation, accounting or instrumentation cost, the **candidate-exclusive workload-only** ceiling is `0.195115712 / (0.195115712 - 0.039776576) = 1.256×` (20.39% of that measured category). Per-seed candidate-only ceilings are 1.444×, 1.125× and 1.285×. These are Amdahl-style theoretical bounds on this timed candidate slice only; they are not predicted end-to-end speedups and do not establish that reuse is semantically safe or that the timed work can be removed.

Several detailed CPU totals appear quantized in increments near 0.004 seconds (for example 0.00398–0.00399 s and their multiples). The profiler reports `clock_getres(CLOCK_PROCESS_CPUTIME_ID)` as 1 ns, which is the clock's nominal reported resolution, not demonstrated accuracy or granularity for these very short measurements. The output's `timer_resolution_scale_seconds` is the nominal resolution multiplied by the number of process-clock reads (about 24–26 microseconds over a run), also not a measured error bar. The observed roughly 4 ms steps are much coarser; existing records and source show repeated process-clock sampling and aggregate per-class timers, but do not identify the kernel/runtime mechanism causing the steps. Per-candidate averages and cross-class CPU allocations therefore have coarse, workload-specific resolution and must not be read as microsecond-accurate costs. No new measurement was made to investigate this behavior.

## Production build-configuration audit (origin/main)

The library is header-only. `Genetik::Genetik`/`genetik_lib` exports C++20 and the strict floating-point requirement (`-fno-fast-math -ffp-contract=off` on GNU/Clang, `/fp:strict` on MSVC) through an interface target. It intentionally does not set optimization flags on consumers. This is correct for downstream compatibility.

| Path | Configuration evidence | Optimization conclusion |
|---|---|---|
| First-party CMake examples and apps, including `genetik_regression_search`, multivariate/prime regression and symbolic quickstarts | Root CMake targets link the interface library; no target-private optimization flag. Caller selects `CMAKE_BUILD_TYPE`. | GNU Release convention uses `-O3 -DNDEBUG`; Debug is intentionally unoptimized/debuggable. Empty build type adds no optimization flag and is effectively an unoptimized GNU build. The target itself does not guarantee Release. |
| CMake benchmark executables | Same target construction and consumer-controlled build type; benchmark options only decide which executables are built. | Release optimizes; Debug is intentional. A benchmark built with empty build type is a configuration error for performance claims, not evidence of an algorithm slowdown. |
| Python extension built through CMake/scikit-build | `pyproject.toml` pins scikit-build-core and declares `cmake.build-type = "Release"`; CMake builds `_native` and links `Genetik::Genetik`. A retained installed-consumer compile command shows `-O3 -DNDEBUG` plus strict FP flags. | Release optimization is configured for the normal wheel build. The Python wrapper does not impose global flags on unrelated consumers. |
| CI qualification | `.github/workflows/ci.yml` deliberately configures Release and Debug matrices; TSan is Debug and separate. | Release performance configuration and Debug/sanitizer correctness configurations are both intentional and should remain. CI configuration is not a production end-user build guarantee. |
| Governed research execution | `scripts/research_execution.py` runs frozen executable artifacts and verifies their hashes; it does not compile them. Campaign adapters likewise execute supplied binaries. | Flags are established only by each frozen build record/manifest, not by the runner. |
| Stage B paired compiler arms | Frozen build record and receipt bind the same compiler/dependencies and O0/O2 executable hashes. | Explicit controlled comparison; O0 is an intentional baseline only. |
| Other direct research compiler recipes | Examples include `research/rational_initializer_vs_ordinary_20261204/BUILD-RECIPE.md` (`-O0`), `research/three_framework_benchmark_20261201/BUILD-RECIPE.md` (`-O1`) and `research/rational_denominator_mutation_20261201/BUILD-RECIPE.md` (`-O2`). The missed-law adapter test compiles with `-O2` only when no external binary is supplied. | These are experiment-specific. Optimization is established for an executed arm only when its frozen build command, executable digest and receipt bind it. Some historical recipes omit strict-FP flags; adapters that accept a supplied binary do not prove which recipe produced it. |

No production symbolic-regression target has a target-specific optimized strict-FP policy: the first-party CMake programs inherit the caller's build type. Most documented run commands explicitly use Release, but an unspecified build type remains an accidental unoptimized route for users and local campaign launchers. Existing `-O0` arms and Debug/sanitizer builds are intentional and must be preserved. Do not solve this by adding optimization flags to the header-only interface target or by changing parent-project globals.

## Ranked engineering opportunities

| Rank | Opportunity | Evidence and defensible scale | Complexity | Correctness/API risk | Validation design |
|---:|---|---|---|---|---|
| 1 | Optimized strict-FP build for first-party performance-sensitive executables | Measured 1.879–2.020× target-process CPU speedup (mean 1.927×) with identical fixed-work trajectories on three seeds. Workload-specific, not a universal promise. | Low: target-scoped Release configuration/preset and documented executable build path. | Low when strict FP remains enabled; test numerical bits and trajectories on supported toolchains. | Paired Release O0/O2 or current-vs-target build, three or more seeds, equal fixed work, report target and internal CPU, fitness bits, candidate/generation/RNG equality. |
| 2 | Reduce wrapper/startup/output-generation overhead | 2.672 s of the 2.934 s worker process-tree lower bound lies outside the measured C++ pre-serialization interval, but cannot be attributed solely to serialization. Potentially large for tiny runs; no defensible fraction of production workloads yet. | Medium: add separately validated runner stages/timing without changing search input or stdout contract. | Low scientific risk; medium measurement/format compatibility risk. | Paired no-op/wrapper and normal execution accounting with identical binary; reconcile process tree, output bytes and supervisor CPU; use a larger fixed-work workload before claiming end-to-end gain. |
| 3 | Exact-expression evaluation/fitting reuse | 491/1,152 (42.62%) observations are exact pre-fit A repeats and consumed 0.039776576 s (20.39%) of candidate-exclusive CPU. This is a workload-specific upper bound on the candidate CPU category, not guaranteed removable time. | Medium/high: key cache by exact tree/constant bits, immutable input/objective, fitting config and numerical environment; bounded lifecycle and memory. | Material: preserving deterministic fit result, public work counters, loss-row accounting, diagnostics, exceptions, cache lifetime and API semantics needs an explicit contract. Identity is syntactic, not mathematical equivalence. | Opt-in prototype in isolated benchmark; compare every candidate result/fitness bit/generation/RNG; report logical candidate/loss work separately from physically executed work; clear cache at run boundary; test invalid/exceptional and signed-zero cases. |
| 4 | Reduce constant-fitting/Jacobian work | 2,231 Jacobians, 4,284 LM objective evaluations and 1,096,704 LM rows; measured Jacobian timer 0.115415 s. Baseline CPU was not separately timed, so fitting's exact total fraction is unknown. | Medium. | High relative to build/wrapper changes: can alter fitted coefficients, local minima and selection order. | Fixed-work paired fitting settings and seeds, exact outputs, loss/jacobian counts, recovery on known synthetic equations and held-out assessment. |
| 5 | Increase structural exploration efficiency | 491 exact duplicates plus 225 coefficient variants are repeated structure/identity observations (62.15%); only 436 run-local structures were evaluated across the 1,152 detailed observations. These counts do not establish wasted CPU or recovery impact. | High. | High: selection/variation changes directly affect search behavior and equation recovery. | New admitted synthetic study with fixed CPU, paired seeds, structural identities, equation recovery and diversity/survival endpoints. |

### Exact-expression reuse assessment

A same-run cache keyed by exact A can in principle be deterministic when the full key includes tree/operator/variable/parameter-sharing identity, IEEE-754 constant bits, fixed training rows/objective, fitting limits/configuration, strict FP environment and any state that affects evaluation. The study's fitting path appears deterministic across repeated identical runs, and the fitter consumes no RNG in the measured setup. That is not by itself sufficient to claim semantics preservation: a hit would skip real loss/Jacobian work, so existing physical work counters and diagnostics must change or gain separate logical-versus-physical fields. It can also suppress exceptions/diagnostic hooks or change timing-based supervisors if those are observable. The existing public API has no cache contract. Do not introduce implicit caching, algebraic equivalence, cross-run reuse or cache-based candidate skipping as a follow-on without an explicitly opt-in design and full equivalence tests.

## Recommended first production optimization

Add a narrowly scoped, first-party symbolic-regression Release configuration/preset for performance-sensitive executables and make their documented build commands select it. Keep strict floating-point flags, retain Debug and sanitizer configurations, leave the header-only target and parent build globals untouched, and do not force optimization on downstream consumers. Validate with the paired fixed-work design above. Acceptance: at least three paired seeds; identical input/configuration and work endpoint; identical candidate outcomes, fitness bits, committed generations and RNG states; strict FP flags verified in the actual compile commands; and median target-process CPU improves by at least 1.5×. This recommendation is justified by the measured build effect and is not an authorization to implement the change in this evidence PR.
