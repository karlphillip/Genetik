# Controlled symbolic throughput profiling plan

## Status and purpose

Plan only. No scientific execution or benchmark was performed. The diagnosis reconciles 297 initialization-inclusive populations in six #114 archive runs and 68 populations / 8,704 committed slots in six #123 baseline arms, but they do not establish equal work or a causal throughput ratio. This plan defines the smallest controlled synthetic measurement that could distinguish candidate/fitting cost from population exploration and instrumentation overhead.

This document authorizes no campaign, target search, solver call, held-out access, or change to accepted evidence. Any execution requires ordinary research admission, frozen protocol and resource accounting. Keep PR #123's incomplete lineage prefixes as historical evidence; do not extend or rewrite them.

## Workloads and controls

Use only generated, deterministic synthetic training rows with nonconstant inputs and nonconstant targets, through the public `symbolicRegression` search path and public fitting/refinement path. Predeclare three workload regimes: (A) small row count with fitting enabled; (B) larger row count with fitting enabled; (C) small row count with fitting disabled, to expose variation, allocation, copy, ranking and publication cost. Generate and hash immutable rows from a recorded seed; do not inject the target formula, inspect target structure, use target lookup, existing research datasets, held-out rows, or stochastic discovery criteria.

Freeze source SHA, compiler/runtime/build, strict FP flags, grammar, population size, elites, crossover/mutation policy, depth/node limits, fitter settings, fit cadence, data generator/hash, seeds, and all limits. Use one caller-owned seeded `RandomContext` per run. Keep default `fitEveryGenerations=1`; if an extra cadence arm is necessary to distinguish fitting, declare it before execution as a separate question, with matching computational-work and trajectory caveats. Use at least three paired seeds per regime, alternate control/treatment order, and report each pair. A qualification smoke path must be synthetic and public-path, bounded, and included in the ceiling; it only estimates feasibility.

## Identity, duplicates, novelty, and funnel

Use exactly two required identities. Neither rewrites the expression.

1. **Exact expression identity (A):** the ordered typed tree/postfix sequence, including operator kinds and metadata, operand order, variable identities, parameter-sharing relationships, and exact IEEE-754 binary64 bit patterns for every constant (including signed zero). Include schema/type distinctions. Do not use rendered text as the key; faithful text can be retained as an audit representation.
2. **Parameter-independent structure identity (B):** preserve topology, operand order, operators, variables, and parameter-sharing relationships; replace tunable constant values with consistently assigned parameter placeholders, so repeated references to one parameter remain the same placeholder. Preserve fixed literal semantics and their exact values/bits. No algebraic simplification, reassociation, commutative sorting, cancellation, constant folding, canonicalization, or other rewriting is permitted for either identity.

Report A and B separately. B measures structural exploration only: it proves neither numeric equivalence nor cache safety and must not be used to merge candidates, reuse fitness, or alter search. Do not require a stronger functional-equivalence tier. Under strict binary64 semantics, algebraic rewrites can change intermediate rounding, intermediate validity, overflow, signed zero, exceptional values, and evaluation order; for example `(1e308 * 1e308) / 1e308` overflows at the first product while `1e308 * (1e308 / 1e308)` does not, and `x + 0` can change signed-zero behavior. A structural key cannot establish equality of outputs or valid domains.

Count, with explicit denominators and stage boundaries:

- Proposed candidate requests, valid/invalid/throwing calls, exact-A duplicates, previously seen B structures with new constants, and unseen B structures.
- Candidates reaching fitness, fitness completion, population commitment, and later survival in a committed population. Distinguish proposals rejected before evaluation from evaluated candidates not selected; count initialization separately from evolutionary generations.
- Per-generation novelty and run-global novelty separately. For each, report unique B structures divided by corresponding proposed, evaluated, and committed denominators; do not mix these scopes. Report initialization uniqueness as its own baseline.
- Unique evaluated B structures and unique committed B structures per process CPU-second (also elapsed-second as supplemental), using the same timed interval and completed-work definitions. Report per-CPU-second structure metrics, not just candidate/s or population/s.
- Parent-to-child exact-A and B changes; crossover/mutation proposals and accepted changes; invalid/rejected proposals, fallback, elite retention, offspring turnover, and generation survival. A structure seen earlier with new constants remains a new exact-A candidate but not a new B structure.

Novelty instruments must observe at proposal, fitness, commit and survival boundaries so that the funnel is auditable. Never estimate a missing funnel stage from a later stage.

## Measurements and non-overlapping cost attribution

Record raw totals and rates with units, denominators, run IDs and generation ranges:

- Candidate requests, valid/invalid/throwing results, A/B duplicate classes, candidates evaluated, committed slots, and CPU/elapsed rates.
- Ordinary loss, fitting baseline and fitting probe calls; actual rows charged by category; candidate calls and full-row loss rows per CPU-second.
- Fit requests/results, accepted parameter steps, proposals, Jacobian/objective work, fit CPU/wall time, and fit share. Separate fit requests from optimizer objective calls and distinguish optimizer arithmetic from objective/loss evaluation.
- Exclusive CPU time for startup, variation/selection, preparation, fitting-exclusive arithmetic, ordinary/baseline/probe loss, publication/ranking/archive, instrumentation/serialization/filesystem, and unassigned residual. Record process total CPU/wall separately. Nested loss inside fitting is charged to loss, not again to fitting-exclusive; exclusive stages must sum to process CPU within stated measurement error. If a method cannot separate nested work, label it inclusive and exclude it from additive totals.
- Allocation count/bytes and copied expression nodes/bytes by stage where a qualified counter exists; disclose counter method and whether it is enabled in the baseline. Record peak RSS method, output bytes, writes/fsyncs, serialization CPU, and filesystem time.
- Committed/unpublished attempts, stop causes, budget used/remaining, failed/aborted runs, and initial population work. Preserve failures and incomplete pairs in the report.

Do not double-count inclusive timers. Candidate objective cost decomposes into preparation plus ordinary loss work (call count, charged rows and expression evaluation); fitting-exclusive work is optimizer/Jacobian arithmetic outside its nested loss calls; variation, allocation/copy, publication, and trace output each have their own exclusive bucket. Reconcile all exclusive buckets plus unassigned residual to process CPU. Wall times may overlap and must not be summed.

## Instrumentation neutrality and disabled-profile throughput

First run fixed-work paired arms with narrow instrumentation on and off, same source and computation, same seeds, alternating order. Fix both candidate request count and actual ordinary/baseline/probe loss calls and rows; verify identical numerical fitness results, A/B keys, published generations, variation/preparation counters, fit results, and final RNG state. Any divergence invalidates the pair for overhead inference. Count-only counters are preferred. Do not put clocks in row/node inner loops in the primary profile; sample or aggregate outside hot loops. Report added allocations, locks, copies, clock calls, cache pressure and trace writes.

Then measure throughput with profiling disabled using the same frozen workload/configurations and paired seeds. The headline is fixed-work process CPU seconds and elapsed seconds for the declared completed work; report candidate/s, valid-candidate/s, unique evaluated/committed B structures per CPU-second, and full-row loss rows/CPU-second as separate denominators. A time-capped termination cannot be recast as fixed-work throughput. Keep startup, initialization, first-call effects, search interval and teardown separately reported, with a predeclared primary interval.

## Budget envelope and feasible allocation

Hard combined limit, including setup and qualification: **30 CPU-minutes and 40 elapsed-minutes** (1,800 CPU-seconds / 2,400 wall-seconds). Stop at either ceiling. Reserve at most 5 CPU / 8 elapsed minutes for build, frozen synthetic-input generation, hashing, synthetic qualification and verification; 7 / 8 for instrumentation-on fixed-work neutrality pairs; 12 / 15 for instrumentation-off paired throughput; and 6 / 9 for reports, reconciliation and contingency. Track CPU and wall prospectively by process and phase; no reservation or unused allowance permits exceeding either combined cap.

The initial throughput matrix is three regimes × three paired seeds × two order-balanced repetitions (18 arms). Instrumentation neutrality uses matching fixed-work pairs and must also fit the same caps. Before freezing the matrix, measure one bounded synthetic public-path smoke duration and multiply the upper estimate by every declared arm, including warmups, repeats, build/qualification and report work. If the upper estimate plus reserves exceeds either cap, reduce the number of workload regimes before freezing, retaining the fitting-enabled small/large contrast and the fitting-disabled control if feasible; document the resulting scope. If it still exceeds either cap, stop and seek a new admission. Never shorten a run after seeing its outcome, drop a slow seed, or use time-based stopping to claim fixed-work throughput. The present feasibility is unknown because the plan was not run.

## Analysis, uncertainty, acceptance and decision

Freeze compiler/runtime/build type, strict FP flags, source SHA, data generator/hash, all settings, seed list, pair order, timer boundaries, counters, workload mix, exclusions and analysis before measurement. Record actual CPU affinity, governor/frequency observations, OS/compiler/runtime, memory pressure and concurrent activity. Do not run builds or qualification concurrently with timing.

For every regime and seed, publish both arms and paired differences/ratios for profiling-disabled process CPU per fixed work, elapsed time, valid-candidate/s, full-row loss rows/s, unique evaluated B/CPU-second and unique committed B/CPU-second. Show all pair values, median and range; use a paired-seed interval only as descriptive uncertainty at three seeds. Preserve failures in denominators and identify missing measures. Report instrumented/uninstrumented fixed-work CPU and wall differences only after neutrality passes. Do not claim significance from the small seed count.

Accept a bottleneck attribution only if exclusive CPU share is material and repeatable across relevant regimes, competing stages are reported, instrumentation neutrality passes, and the same pattern remains in profiling-disabled fixed-work results. Prioritize a follow-up when an exclusive stage is at least 15% median process CPU or profiling-disabled end-to-end throughput changes by at least 10% repeatably with paired uncertainty excluding zero. These are engineering prioritization thresholds, not scientific-quality claims. If intervals span material speedup and slowdown or regimes disagree, report “inconclusive/workload-dependent.” Fewer candidates, commits, fitter calls or more generations under a wall cap alone never establishes an improvement.

The decision is one of: (a) attribute a measured, repeatable cost to a specific exclusive stage and propose one bounded follow-up; (b) report workload-dependent attribution; or (c) report inconclusive due to uncertainty, neutrality failure, incomplete work or budget feasibility. Any implementation or scientific/target workload requires separate authorization and review.

## Reviewer challenge and admission rules

The independent reviewer must challenge archive/provenance assumptions; identity soundness and numeric semantics; incomplete trace limitations; candidate/commit/survival denominators; initialization versus evolution; within-generation versus run-global novelty; fitting/Jacobian/loss accounting; nested cost double counting; omitted allocation/copy/publication/serialization/filesystem work; instrumentation distortion; PySR mechanism assumptions; CPU versus wall limits; and the full 30 CPU-minute / 40 elapsed-minute feasibility arithmetic. Verify the protocol hashes and counts against [the diagnosis](SYMBOLIC_THROUGHPUT_DIAGNOSIS.md). Reject any stronger equivalence identity, rewrite-based deduplication, inferred missing trace coverage, target/held-out use, frozen-evidence modification, or profiling run without normal admission.

Required acceptance criteria: evidence verifier and source-tree hygiene pass; both documents contain the requested provenance/comparability, trace/uncertainty, cost-model, ranked-hypothesis, identity, novelty/funnel, profiling-budget and decision topics; local references resolve. The profile remains unexecuted and within its declared inclusive resource envelope. No policy, threshold, research accounting, queue implementation, or authorization rule is changed here.
