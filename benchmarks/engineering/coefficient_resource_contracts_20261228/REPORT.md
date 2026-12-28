# Coefficient reconstruction resource qualification on x86-64

The revised benchmark-only postprocessor matched the live combined Python
policy for every saved incumbent tested. The work ceiling and evaluation
ceiling are independently enforced. The memory setting controls an
explicitly defined estimate. This revision makes no promise of a hard
total byte cap or immediate interruption of the native MSE pass.

[Implementation](CoefficientReconstruction.hpp) · [Contract and reproduction](README.md) ·
[Release observations](evidence/revised.log) · [ARM64 handoff](JETSON_TASK.md)

## Which review findings reproduced?

The [review](https://github.com/karlphillip/Genetik/blob/de26d3da83a215ea636a5f70c283df9c2b68259f/benchmarks/engineering/native_coefficient_portability_results_20261228/SOURCE_REVIEW.md)
correctly identified missing capacity validation. I could reproduce the
acceptance of an out-of-range setting. I could not reproduce a ninth
trial or an out-of-range exception. There are four radii and two sources.
Each iteration can append at most one trial, including when both sources
produce the same expressions.

The [capacity test](capacity.cpp) uses four coefficient errors in different
radius bands to fill every slot. On the [old header](evidence/previous.log),
both 9 and SIZE_MAX permitted eight proposals and 99 evaluations. The
new regression failed on the old header with `over-cap configuration accepted`.
The revised header returns `invalidConfig` before work for both inputs,
and `budget` with zero work at zero. At eight it still performs the same
eight trials. A compile-time assertion binds the two four-radius sequences
to capacity, and storage is checked at the point of insertion.

The original scratch and evaluation counters had narrower scopes than a
total resource bound. The revision distinguishes an evaluation, a logical
work unit, an estimated scratch payload and retained node bytes. It rejects
a temporary grammar and documents the borrowed lifetimes. Removing
a zero offset can change an output zero's sign. A regression demonstrates
that behavior. A second example passes every probe and still has an
interior logarithm singularity. Both limitations apply to this revision.

## Budget and cancellation tests

The three-row two-family test independently counts 2,583 work units and 39
evaluations. Every smaller integer limit for each budget returned a stop,
stayed within that limit and left the original expression selected. Exact
limits for both budgets and scratch succeeded together. The test also
covers overflows on the first MSE row, zero tolerance with an underflowed
square, constants at the limit, unsupported objectives and dimensions,
invalid grammars, exact ties and a partial trial with no score.

The [instrumented allocation executable](allocations.cpp) checks the
allocator pattern of a real native MSE call. It requests cancellation
at the first stack allocation of the ninth MSE pass after a provisional
winner has already been found. The pass completes, accounting includes
all 9 × 128 = 1,152 loss rows, the interrupted trial has no published
score and the original selection and metrics are restored. An injected
allocation failure unwinds the tracked allocations and propagates. This
is a toolchain-sensitive test. It checks its allocation assumptions and
must be requalified on the target host.

## Allocation traffic

The implementation reuses one existing Genetik evaluation workspace for
the explicit training and probe predictions. Native loss measurement
continues to own its own workspace. The following measurements count
ordinary C++ new/new[] requested payload inside reconstruction. They
exclude allocator metadata, over-aligned allocations, direct C allocation,
call stacks and caller-owned problem and incumbent. The result is alive
when retained bytes are sampled. These are individual deterministic
stress cases with eight retained trials.

| Nodes / rows | Calls before → after | Cumulative bytes before → after | Peak live bytes before → after |
|---|---:|---:|---:|
| 7 / 128 | 1,293 → 115 | 89,322 → 23,354 | 5,119 → 5,175 |
| 31 / 128 | 1,361 → 129 | 366,896 → 61,360 | 17,977 → 18,225 |
| 31 / 4,096 | 37,073 → 129 | 9,223,472 → 61,360 | 17,977 → 18,225 |

Peak live payload grew by 248 bytes on both 31-node cases because the
workspace remains alive. The allocation traffic fell substantially.
For both 31-node cases the scratch estimate was 7,808 bytes and retained
node payload was 11,904 bytes. Neither is a measurement of peak memory.
There was no throughput comparison.

## Archived compatibility

All runs here used x86-64 GCC 14.2.0, C++20 with -O3, -DNDEBUG,
-fno-fast-math and -ffp-contract=off, and Python 3.12.16 on Linux. We
reconstructed training rows, verified their hashes and extracted original
fitter outputs from the receipts. We reran proposal generation, scoring,
selection and assessment. No fit or search was started. The last two
archives share the same 240 IDs.

| Saved inputs | IDs | Incumbents | Trials | Native vs live Python differences | IDs differing from saved scores |
|---|---:|---:|---:|---:|---:|
| [106 series, x86-64](evidence/first.json) | 240 | 206 | 590 | 0 | 0 |
| [116 series, x86-64](evidence/x86_64.json) | 240 | 204 | 554 | 0 | 0 |
| [116 series, ARM64](evidence/aarch64.json) | 240 | 204 | 554 | 0 | 188 |

The ARM64 row is an x86-64 replay of the archived ARM64 incumbents.
The 188 differences are the union of 160 IDs with trial L2 differences,
167 with relative residual differences and 77 with a selected score
difference. Maximum distances were 10 binary64 steps for L2, 12 for the
relative residual and zero for MSE. All observed proposal trees, order,
admission decisions, winners, evaluations, assessments and identity
dispositions agreed. The older 203-ID finding used the 106 series and
the opposite host direction. Cross-host score equality is not claimed.

The [recorded replay](evidence/replay.log) used 13.36 process-tree CPU
seconds and 12.79 elapsed seconds. That scope excludes compilation, tests,
other diagnostic replays and publication. Repeated local replays produced
byte-identical per-archive decision comparison files. These checks do not
add new recovery observations. The two 116-series rows reproduce the
same 131 restricted real-function identities. The remaining 73 returned
fits have interval counterexamples, and 36 upstream fits declined.

Release contracts, two-translation-unit linkage, 24 original Python
tests and the archive audits passed. Separate [sanitizer checks](evidence/instrumentation.log)
passed for ASan/UBSan on the contracts, capacity and boundary tests, and
TSan on the threaded contract. Leak detection was disabled. The isolated
allocation test ran in Release only. No installed-package, independent
review of the revision, hosted CI or live ARM64 claim is made here.

## Decision

Request a target-host replay and independent review of the revised
contract before proposing a public API. If a caller needs a guaranteed
byte ceiling, a different storage design must first cover the parser,
evaluation and retained expressions. No production code, defaults or
previous evidence changed.
