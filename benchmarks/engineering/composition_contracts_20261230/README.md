# Nonlinear composition contracts

This directory contains a standalone C++20 engineering prototype. The question is whether a caller can stop a solve, account for work already consumed, and reproduce the two profiled retries that were missing from the [ARM64 sanitizer run](https://github.com/karlphillip/Genetik/blob/df0ee350768b489efc153a8e54ac32176a1e4c34/benchmarks/engineering/intercept_retry_api_bridge_arm64_20261230/REPORT.md). The [Jetson task](JETSON_TASK.md) contains the reproduction steps. Nothing here is installed or called by `symbolicRegression()`.

## Model and admission

The [earlier extraction](https://github.com/karlphillip/Genetik/tree/0153fdb36ac2c8c96832b27be72aa8443acc64f5/benchmarks/engineering/intercept_retry_api_bridge_20261230) defines the reference policy and its evidence. This revision retains the fixed candidate dictionary, floating-point operation order, fitting limits, ranking and selection rules. The two policy options are `original` (N) and `ranked` (S).

- The problem must be a native training problem with 128 rows, three inputs per row, unweighted MSE, finite inputs in [-1,1] and finite targets of magnitude at most 1e8. The required limits admit 31 nodes, depth 8, 30 arithmetic operations and constants up to magnitude 2. Constant responses and numerically vanishing dictionary columns are declined.
- The dictionary uses input variables and degree-two products. It constructs transformed atoms, sums inside one call, and products of transformed or raw terms. It cannot supply a cubic argument inside a sine. The previous failure on the triple-sine family therefore remains a structural limitation.
- Eight ordinary starts include two singles and six pairs. If necessary N can retry the first exhausted pair among slots 2 through 6 without a root offset. S appends one profiled-intercept fit only if N still has no admissible winner, at least 128 attempts remain, and an eligible exhausted ordinary start exists. It chooses the lowest finite nonnegative relative residual, with earlier slots winning ties. The unchanged clipped seed supplies the nonlinear parameters.
- Screening uses ordinary sums and direct two-column projections with a determinant cutoff. This is a ranking heuristic. Final admission uses the reconstructed expression and training relative L2 at most 1e-12. Neither that bound nor training-derived probes establish an equation identity or continuous-domain validity. Noisy data and general multivariate composition are outside this qualification.

## What is bounded

`CompositionPlan` states the fixed limits. `CompositionOptions` can refuse a caller's smaller allowance. Larger allowances do not enlarge the search. `CompositionWork` reports separate units because a screening visit, a training loss and a reconstruction evaluation have different costs.

| Phase | Limit and accounting |
|---|---|
| Preparation | Nine primitive vectors, 1,152 primary and 45 secondary columns. Counters record completed primitives and columns. |
| Screening | 52,992 visits including skipped singular pairs, followed by 160 tangent scores. The estimated payload must fit before construction. |
| Fitting | At most 10 starts. A maximum of 128 loss attempts per start and 1,152 combined. No partial final start is scheduled. LM uses its native 100M mathematical-operation setting and 64 MiB workspace setting per start. Ordinary scoring rows and operations are separate from LM diagnostics. Profile work already included in LM must not be added again. |
| Reconstruction | Up to 100,000 evaluations and 4M work units per start. Aggregate defaults are 1M and 40M. Each call receives the lesser of the native cap and the remaining allowance. Actual debits include partial results on termination. The native scratch estimate limit is 65,536 bytes per start. |
| Publication | A successful call owns its returned expression. A cancelled or over-budget solve exposes counters and no winner, even if an earlier trial was admissible. Ordinary allocation and unexpected operational exceptions propagate. |

The default 2 MiB screen allowance covers the modeled storage for the library and pool objects, primitive and column elements, shortlist elements including temporary insertion, the largest ranking copy, selected starts and projection scratch. `estimatedScreenBytes()` reports the ABI-specific estimate. It excludes allocator metadata, implementation-specific excess capacity, nested expression storage, input and result objects, stack temporaries beyond the modeled scratch, native solver storage and runtime overhead. The library remains live while fitting. These figures do not bound total allocated bytes, process RSS or machine instructions. The external process limits used in previous Release studies are separate.

## Cancellation and concurrency

The optional `ExecutionContext` is borrowed until return. Keep it alive and only request stop during the call. Each request is cooperative. A stop racing the last publication poll can arrive after a completed result. There is no wall-time guarantee.

- Poll before validation, during dictionary generation, at each primary screening block, between tangent projections, before fits, around reconstruction and before publication.
- Ordinary and offset-free fits attach the context to `TrainingObjective`. If a stop prevents the next loss, the objective still reports its charged attempts, rows and operations. `ordinaryLMComplete=false` warns that the interrupted solver did not return an aggregate LM record. Earlier finished LM records are retained.
- A profiled residual callback forwards a pending stop to the native solver's local atomic stop flag. The solver can finish the current bounded evaluation and return its counters. Reconstruction retains its native polling, including a possible in-flight 128-row MSE pass.
- The internal test observer coordinates two separate calls on immutable training input. There is no global callback or mutable shared fit state. The public entry point passes a null observer.

## Focused checks

`qualify.sh` extracts pinned inputs from Git and keeps the original and revised quoted headers in separate source directories. Only IDs 141900100 and 141900201 from the old engineering fixtures are replayed. Each must still have a successful profile winner. The runner checks each training SHA-256 and compares all saved start, profile and final output lines exactly against the matching host archive. It requires a numeric RSS field but excludes that varying value from equality. A timeout is recorded separately and the other ID is still attempted. The two original sanitized cases close the old coverage gap only on a host where both complete successfully.

The revised worker is checked in Release and under ASan/UBSan. Prior contract tests link a second translation unit. New tests exercise exact and insufficient budgets, a stop before an ordinary loss, independent concurrent fits with cancellation inside a profile callback, vanishing columns, a near-dependent pair with subtractive cancellation, and a tiny cubic response whose squared errors can underflow. TSan runs separately on the overlap test. Leak detection is disabled for ASan. See [the x86-64 results](REPORT.md) for measured outcomes and limitations.
