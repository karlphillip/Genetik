# Independent source review

Review target: `d8ff9e7400e6a340569b5aaf5447e6b0a3cf0224`, specifically the
benchmark-local `CoefficientReconstruction.hpp`, tests and contract docs.
This was a fresh read-only review by a separate reviewer. No source was
modified during review.

## Findings

No concrete correctness blocker was found under the implementation's
documented benchmark-local contract.

- `CoefficientReconstruction.hpp:254-258` rejects proposal caps above the
  fixed eight-trial capacity before any work. The insertion path at
  `:330-335` checks both configured and physical storage capacity.
- `:100-107` checks each charged block against the remaining work and
  evaluation budgets before entering it. Proposal denominator work,
  materialization, deduplication, explicit row/probe evaluation and native
  MSE work are all charged. The MSE path reserves the full supported row
  count before entry and adds the actual attempted rows returned by
  `measure()` at `:234-249`.
- Stable `hypot` L2 accumulation and explicit zero-tolerance admission
  avoid accepting a positive residual merely because squared residuals
  underflow. Strict `<` selection at `:341` leaves an exact tie with the
  earlier candidate, yielding deterministic order.
- Cancellation is checked after native measurement and before completion.
  The wrapper at `:358-363` removes provisional replacement state on a
  stop. The allocation test exercises a stop during the final native pass,
  accounts all 1,152 rows, and verifies incumbent restoration.
- The `Config` holds borrowed grammar and cancellation references; the
  lifetime/immutability rule is documented. Construction from a temporary
  grammar is disabled.

## Resource-contract limitation

The memory option is only an estimate gate, not a hard allocation bound.
The estimate at `CoefficientReconstruction.hpp:113-119` models selected
payloads but excludes parser internals, vector capacity excess, allocator
metadata, stack frames, exceptions and library/runtime overhead. The test
probe overrides ordinary `new`/`new[]`, not aligned allocation, direct C
allocation or all runtime storage. Retained-node accounting also counts
logical node and subtree-size payload rather than vector capacity. This is
adequate only if an eventual opt-in API calls it an estimated scratch
contract and explicitly avoids a strict total-memory claim.

Cancellation is not immediate inside `RegressionProblem::measure()`: it is
observed after the current native pass, which can include up to 4,096 rows.
The full pass is precharged and accounted, but applications requiring a
prompt cancellation guarantee need a cooperative evaluator API.

## Recommendation

The revised prototype is qualified for the stated replay and for continued
explicitly opt-in experimentation. Before a public API, either preserve the
estimate-only and pass-granularity semantics conspicuously, or redesign
storage/evaluation to provide stronger resource and cancellation guarantees.
