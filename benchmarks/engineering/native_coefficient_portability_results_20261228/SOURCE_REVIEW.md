# Independent read-only source review

Reviewed source:
`investigation/native-coefficient-reconstruction-20261228` at
`bda31ad0357468ffa5529dd1e2f1eff5be47a441`, specifically
`benchmarks/engineering/native_coefficient_reconstruction_20261228/CoefficientReconstruction.hpp`,
against its README, protocol, contract tests, and ARM64 qualification.
Review date: 2026-12-28. No source was changed during review.

The reviewer found the frozen policy's ordered R-then-D proposal generation,
strict-less winner replacement, typed round-trip, and tested determinism
sound. The following issues should be addressed before representing this as
a production resource-bounded API:

1. `Config::maxProposals` has no upper validation against the fixed
   eight-slot `Result::trials`. A value over eight can reach
   `std::array::at` and throw instead of returning a documented status.
2. `maxScratchBytes` counts only `Scratch` and two logical postfix payloads.
   It excludes the node copy, candidate vector capacity, parse/serialize and
   expression allocations, retained results, evaluator/fitness storage, and
   allocator overhead. It is not a hard total-memory bound.
3. `maxEvaluations` counts prediction rows, probes, and loss rows, but not
   scanning, proposing/rounding, representation comparison, materialization,
   serialization, parsing, or allocation. It is an evaluation ceiling, not a
   total work ceiling.
4. Cancellation is checked between explicit evaluations and around the full
   bounded `RegressionProblem::measure()` call. That pass is not interruptible
   from this API; its consumed rows are counted after it returns.
5. The config borrows the grammar and optional cancellation context for the
   duration of the synchronous call. Document these lifetimes explicitly.
6. Zero-offset cleanup preserves real-function values but not necessarily
   signed-zero behavior under binary64. Finite probes and observed-box corners
   are not a proof of global domain validity.

Recommendation: suitable to continue as an explicitly opt-in standalone
postprocessor prototype. Before production, validate capacity and inputs
before work, make memory/work guarantees precise (or enforce them with a
budgeted allocator/fixed-capacity storage), and add the boundary/cancellation
tests listed in REPORT.md. Keep it detached from default evolutionary search.
