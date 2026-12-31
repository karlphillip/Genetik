# Phase 3A solver complementarity feasibility

This is a local benchmark-engineering artifact based on production main
`531d4536864ba186459c359b2f2dd882192446be` (tree
`beb66320fd23d9cbb31adb6cb90ccaf4f410b1ca`). It adds a small CLI adapter and
fixed deterministic engineering fixtures. It does **not** change library code,
defaults, or the search driver and it does not run the prospective pilot.

The adapter exposes eligibility, attempted invocation, native outcome, common
training rescore, expression serialization round-trip, complexity, solver-native
work, CPU, elapsed time, and the solver's cancellation contract as one JSONL
record per invocation. Unsupported metadata combinations are rejected before
the native API is called. A native refusal after invocation remains an attempted
failure. `rational2` exports `Model::expression`, which is already the complete
quotient; `denominatorExpression` is retained by the API for separate domain
assessment and must not be divided into the expression a second time.

The Python qualification runner is a deterministic contract test. Its fixtures
are checked-in code, not a scientific dataset panel. Their scores must not be
interpreted as solver recovery rates or used to select portfolio parameters.

See [REPORT.md](REPORT.md), [PROTOCOL.md](PROTOCOL.md), and
[REPRODUCE.md](REPRODUCE.md).
