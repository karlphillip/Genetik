# Phase 3A solver complementarity feasibility

This is a local benchmark-engineering artifact based on production main
`531d4536864ba186459c359b2f2dd882192446be` (tree
`beb66320fd23d9cbb31adb6cb90ccaf4f410b1ca`). It adds a small CLI adapter and
fixed deterministic engineering fixtures. It does **not** change library code,
defaults, or the search driver and it does not run the prospective pilot.

The adapter exposes eligibility, invocation/termination state, native
admission when defined, candidate return, common checked training rescore,
expression serialization round-trip, complexity, solver-native work,
process-tree CPU, elapsed time and cancellation contract. Every disposition
stays distinct: an evolutionary candidate is not a native admission or a
mathematical recovery, and a common-rescore failure is not folded into native
status. Unsupported metadata combinations are rejected before the native API
is called. A native refusal after invocation remains an attempted outcome.
`rational2` exports `Model::expression`, which is already the complete
quotient; `denominatorExpression` is retained by the API for separate domain
assessment and must not be divided into the expression a second time.

The qualification parent verifies the actual staged stdin digest, complete
stdin delivery, run/task/seed identity, effective configuration, command,
runner result and output bytes. The local parent records those bytes/metrics
in a qualification receipt. It uses the repository bounded process runner,
single-CPU `taskset` pinning and separate process-tree CPU, supervisor
CPU, wall and sampled RSS accounting. Its disposable local receipt is not a
ledger-authenticated campaign receipt; a future campaign must retain the
repository manifest, runner, ledger-binding and verifier stages.

The Python qualification runner is a deterministic contract test. Its fixtures
are checked-in code, not a scientific dataset panel. Their scores must not be
interpreted as solver recovery rates or used to select portfolio parameters.

Phase 3A is the fixed 24-dataset, 120-invocation complementarity pilot. It does
not include operational routing, budget recycling or an adaptive portfolio;
those are reserved for a future Phase 3B comparison. See
[REPORT.md](REPORT.md), [PROTOCOL.md](PROTOCOL.md), and
[REPRODUCE.md](REPRODUCE.md). The scientific pilot was not executed.
