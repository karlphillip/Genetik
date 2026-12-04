# Three-framework benchmark: qualification stop

## Outcome

No target search or rational-fitter control was launched. The 60 authorized target-search slots remain unused. The benchmark stopped at synthetic model-capture qualification because no successful three-framework preflight passed the independent prediction check. Target results, framework standings, recovery rates, paired outcomes, structural recovery, domain validity, and initializer comparisons are therefore **not available**. No performance recommendation is supported by this run.

The four preflight invocations consumed by qualification remain charged in the frozen process ledger. Their original receipts and stdout/stderr are preserved under `frozen-program/runs/`. The bounded-package integrity verifier reports `valid`; that verifies receipt and ledger integrity, not successful qualification.

| Preflight run | Result | Captured equation | CPU charged (s) | Wall charged (s) | Diagnosis |
|---|---|---:|---:|---:|---|
| Genetik | `supervisor_cpu_limit` | No | 123.000000 | 123.000000 | Isolated supervisor stopped at its 3 s allowance; child process-tree CPU observed as 3.056132 s. |
| PySR | `supervisor_cpu_limit` | No | 123.000000 | 123.000000 | Isolated supervisor stopped at its 3 s allowance; child process-tree CPU observed as 3.018523 s. |
| PyOperon | `nonzero_exit` | No | 5.825240 | 7.070948 | Pinned API rejected `max_time` supplied as a float; its constructor requires an integer. |
| Independent preflight scorer | `nonzero_exit` | No | 3.872176 | 4.213527 | Correctly rejected all three framework preflight records because each lacked a captured model. |
| **Total** |  |  | **255.697416** | **257.284475** | 4 of 70 reserved process invocations. |

The Genetik and PySR supervisor failures occurred after 66.716191 s and 53.449344 s wall time respectively; the ledger charged each at the full 123 s bound. They are incomplete model captures, not evidence that the underlying searches returned no candidate. PySR left an internal checkpoint, but neither supervisor produced a bounded output model; that checkpoint is not scored as a winner. PyOperon's adapter exception is a reproducible preparation issue. The scorer failure is expected fail-closed behavior.

## Accounting and preservation

- Target launches: **0 / 60**. Specialist controls: **0 / 2**.
- Qualification process invocations: **4**, all represented by receipts.
- Charged CPU and wall totals above include the bounded runner's supervisor allowance.
- Frozen protocol SHA-256: `2ca517e5914b5affbdd879f298cdf7de4c82c86588072714433b68412f8fe26b`.
- The persistent ledger remains the single study ledger. Its current verified snapshot is `ledger-snapshot.json`.
- No frozen protocol, input, task, split, or run configuration was edited after execution began. No failed invocation was retried and no target call was made.

The protocol is preserved for audit. Because qualification did not pass, this package does not support a comparison among Genetik, PySR, and PyOperon. Any future benchmark requires a separately approved run using a correctly qualified adapter and deadline supervisor.
