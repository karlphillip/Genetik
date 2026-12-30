# ARM64 qualification: profiled composition contracts

## Decision

The focused Release replay and contract suite passed where they completed. The two revised Release replays exactly matched the retained ARM64 output decisions and expressions for cases `141900100` and `141900201`. The original and revised ASan/UBSan fixture replays each hit the fixed 900 CPU-second child limit on both cases, producing no candidate output or sanitizer diagnostic. The ASan concurrent contract also hit that CPU limit. Those are incomplete checks, not sanitizer passes or memory-safety findings.

**Recommendation: not ready for an opt-in production API proposal yet.** The source-level contract review and completed Release/TSan checks are encouraging, but the prescribed archived sanitizer parity requirement was not met. A later proposal should also retain the explicit distinction between `estimatedScreenBytes()` and a hard total-allocation or RSS ceiling.

## Pins and scope

- Tested handoff: `6d5c250fef8d1a73b0f2fc90fb2b35ee88ab8641`.
- Direct parent and production base: `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`.
- `origin/main` remained at the production base during this qualification.
- Original API-bridge source/reference: `0153fdb36ac2c8c96832b27be72aa8443acc64f5`.
- Prior ARM64 qualification evidence: `df0ee350768b489efc153a8e54ac32176a1e4c34`.
- Frozen retry fixtures/reference output: `f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93`.

Only the two retained retry fixtures and focused C++ contract tests were run. The 164-output Release qualification, the 768-case study, fresh datasets, upstream fitting panels and assessment scoring were not run.

Environment: ARM64 (`aarch64`), GCC 13.3.0, Python 3.12.3, Ubuntu 24.04 / Jetson kernel `6.8.12-1021-tegra`. Compiler flags and input/source digests are retained in [`qualification/build.txt`](qualification/build.txt). The run follows the exact commands in [`REPRODUCE.md`](REPRODUCE.md); the result tree has a SHA-256 manifest.

## Archived retry fixtures

The comparison runner re-derived training rows from the pinned fixture source and verified these training SHA-256 values before starting each child:

| Case | Training SHA-256 | Original ASan/UBSan | Revised ASan/UBSan | Revised Release |
|---|---|---|---|---|
| 141900100 | `d38dcc4bf81fc10c001e08b5c906e4557363930fdec3b150f86cc13b27d7d562` | Failed at CPU limit; no output | Failed at CPU limit; no output | Passed, exact retained lines |
| 141900201 | `c6932eab0ef5539cf5de377b0eba7b9aeac0fc1462a53d37557585d00250080b` | Failed at CPU limit; no output | Failed at CPU limit; no output | Passed, exact retained lines |

Each ASan/UBSan child was terminated at approximately 900 CPU seconds (`returncode=-9`, about 902 seconds elapsed). Their stderr was empty; no ASan/UBSan finding was reported. They are failed parity attempts because the required profiled winners were not produced, not clean sanitizer passes. Original-header attempts used about 899.94–899.98 CPU seconds. Revised-header attempts used about 899.95–899.98 CPU seconds.

Both revised Release cases passed in 0.27 CPU seconds each (0.2819 and 0.2699 elapsed seconds); peak RSS was 12,292 KiB. Every retained non-RSS output line matched exactly, including the profiled winner and final expression. The winners were slot 9; fitting attempts were 948 and 903. The full saved records and output are in [`qualification/revised-release/`](qualification/revised-release/). RSS is allowed to vary and is checked only for a valid numeric field by the prescribed runner.

## Contract results

| Check | Result | Detail |
|---|---|---|
| Python retry-driver tests | Pass | 2 tests; timeout/partial-output, second-child execution and mismatch refusal cases. |
| Existing Release contracts, including two translation units | Pass | `Composition contracts passed`. |
| Release budget/cancellation contracts | Pass | Screen estimate: 1,360,072 bytes; exact reconstruction boundary: 264,237 units and 5,733 evaluations; partial debit and no-winner checks passed. |
| Release degenerate/numerical edge contracts | Pass | One singular pair; near-dependent design refused; tiny cubic response refused despite squared-error underflow. |
| Release overlapping calls | Pass | Stopped profiled side: 854 fitting attempts; successful peer: 948; 95 peer profile evaluations. |
| ASan/UBSan budget contracts | Pass | Same counters as Release; no stderr. |
| ASan/UBSan edge contracts | Pass | Same singular/near-dependent/tiny-response outcomes; no stderr. |
| ASan/UBSan concurrent contract | Incomplete | Child terminated by its 900 CPU-second limit with exit 137, empty stdout/stderr. No sanitizer diagnostic; no completion claim. |
| TSan concurrent contract | Pass | `profile_cancelled_after=1 peer_evaluations=95 charged_attempts=854`; no stderr. |

The full machine-readable `status.tsv`, stdout/stderr, and successful Release/ASan/TSan contract outputs are preserved under [`qualification/`](qualification/). The wrapper’s sanitized shell diagnostic records the CPU-limit kill without the machine-local PID.

## Independent source review

A fresh read-only review of the exact pinned `Composition.hpp` found no correctness blocker in bounded debits, returned-expression ownership, incumbent publication, stop propagation or shared mutable state. The reviewer independently noted that `estimatedScreenBytes()` is explicitly a payload estimate, not a process-wide allocation/RSS cap. It excludes per-fit observation/parameter allocations, allocator metadata and runtime overhead; a public API must preserve that distinction or define a stronger cap. Cancellation is cooperative, and a stop racing the last publication poll can arrive after a completed result, as documented.

The source’s key contracts are in [`Composition.hpp`](../composition_contracts_20261230/Composition.hpp): the separate limits and counters near the declarations, the screen estimate around `estimatedScreenBytes()`, profile residual/Jacobian accounting in `profileResidualAndJacobian()`, and cumulative reconstruction debits and final publication in `run()`. The public entry point remains benchmark-only and does not alter installed headers, defaults, or `symbolicRegression()`.

## Limitations

- Required sanitizer fixture parity did not complete under the fixed cap. The longer limit did not make these ARM64 ASan/UBSan runs finish; no retry or limit increase was made.
- ASan/UBSan concurrent qualification is also incomplete. TSan and the same concurrent contract in Release passed.
- These are focused contract/portability results for a fixed three-variable, 128-row model family, not a scientific recovery result or a general solver qualification.
- The prototype’s resource estimates and cancellation guarantees remain scoped as documented in its README; they are not hard process-memory or wall-time guarantees.
