# ARM64 qualification report

## Decision

The revised benchmark-local prototype passed the documented ARM64
portability and resource-contract qualification. Same-host native results
match the live reference and the retained ARM64 record exactly across the
scheduled 240 cases. Contract, boundary, cancellation, allocation, Release,
ASan/UBSan, TSan and Python archive tests passed.

The source is suitable for continued **explicitly estimate-bounded,
opt-in prototype** work. The memory estimate is not a hard allocation or RSS
limit, and native MSE cancellation is cooperative only between full measure
passes. A future API must retain those limits in its documented contract or
replace them with stronger mechanisms. This qualification does not authorize
or propose a production change.

## Source and setup

- Source revision: `d8ff9e7400e6a340569b5aaf5447e6b0a3cf0224`.
- Direct parent and production reference: `64aa0f9abab7a05c4fbf3ce75a22cfe519258cc8`.
- ARM64: Linux `aarch64`, GCC 13.3.0, Python 3.12.3.
- Release flags: `-std=c++20 -pthread -O3 -DNDEBUG -ffp-contract=off -fno-fast-math -Wall -Wextra -Wpedantic`.
- Frozen source-package checksums passed before execution.

The `verify.sh` path compiled the old and revised standalone headers against
the same fixtures, ran the three capacity/boundary/allocation contracts,
executed 24 Python unit tests, then rescored all three archived inputs using
the existing train/score/assess commands. It did not dispatch any scheduled
fit. The total measured shell process tree for this full path was 134.575 s
CPU (117.924 user + 16.651 system) and 134.305 s elapsed. The separate
sanitizer path took 66.337 s CPU (63.655 user + 2.682 system) and 66.637 s
elapsed. Combined measured qualification was about 200.912 process CPU
seconds and 200.942 elapsed seconds, below the authorized 1,200/1,800
seconds. The separate source-review and report-writing overhead was not
individually timed.

## Capacity and boundary corrections

The frozen old-header test reproduced acceptance of `maxProposals=9` and
`SIZE_MAX`, with eight retained trials and 99 row evaluations in each case.
That was an invalid configuration silently accepted, not an array exception.
The revised header returns `invalidConfig` before work for both values. A
zero proposal cap returns `budget` before work; capacity eight preserves all
eight trials and expected work. A compile-time assertion binds the two
four-radius proposal families to the fixed capacity, and storage is checked
again before insertion.

The exact three-row boundary fixture used 2,583 work units and 39 row
evaluations. Every strict smaller integer allowance for each axis stopped
within both limits, with no stale winner. Exact work/evaluation/scratch limits
completed; one byte less scratch stopped before work. The suite also covered
the full-pass reservation and actual row accounting when MSE rejects early,
near-zero and zero residuals, underflowed squared residuals, overflow on the
first native loss row, unsupported shape/objective/grammar cases, signed-zero
behavior, ties and interrupted partial trial state.

## Allocation probe

The probe replaces ordinary `new`/`new[]` only in its dedicated Release test.
It calibrates that a native MSE call uses one allocation of the expected
payload before using that event to request cancellation inside the ninth
native pass. Results count requested payload and include returned-trial
payload while the result is alive. They exclude allocator metadata, aligned
and direct-C allocations, call stacks and caller-owned problem/incumbent.
They are not RSS or a hard total-memory measurement.

| Nodes / rows | Allocation calls before → revised | Cumulative bytes before → revised | Peak live payload before → revised |
|---|---:|---:|---:|
| 7 / 128 | 1,293 → 115 | 89,322 → 23,354 | 5,119 → 5,175 |
| 31 / 128 | 1,361 → 129 | 366,896 → 61,360 | 17,977 → 18,225 |
| 31 / 4,096 | 37,073 → 129 | 9,223,472 → 61,360 | 17,977 → 18,225 |

The revised `scratchEstimate` was 2,048 bytes for the 7-node case and 7,808
bytes for both 31-node cases. Retained-node payload was 2,688 and 11,904
bytes, respectively. Peak live payload is slightly higher than before (+56
or +248 bytes) because the evaluation workspace stays alive. Allocation
traffic fell sharply. No RSS claim is made.

## Cancellation and failure semantics

The test requested cancellation on the calibrated first allocation of the
final native MSE call, after the reference path already had a provisional
winner. `measure()` completed its 128-row pass; total result accounting
reported all 1,152 loss rows across nine calls. The final trial remained
unscored, cancellation discarded the provisional replacement and restored
the original selection. Injected `bad_alloc` unwound tracked allocations and
propagated. The implementation therefore does not promise immediate
mid-measure cancellation; at the maximum supported 4,096 rows one full pass
can finish before the stop is observed.

## Archived replay and platform comparison

Each row below is one archived input with 240 saved IDs. Replays use saved
incumbents and training records only; they add no scientific samples.

| Input archive | Returned / refused | Trials | Proved restricted canonical identities | Same-host mismatches | Saved-score differences |
|---|---:|---:|---:|---:|---:|
| 106-series archive, replayed on ARM64 | 206 / 34 | 590 | 126 | 0 | 203 |
| 116-series x86-64 archive, replayed on ARM64 | 204 / 36 | 554 | 131 | 0 | 188 |
| 116-series ARM64 archive, replayed on ARM64 | 204 / 36 | 554 | 131 | 0 | 0 |

The first archive differences are the expected cross-host `l2`, `relative`
and `selected_score` fields; their maximum ULP distances are 9, 14 and 0
MSE ULPs. Against the 116-series x86-64 archive, 188 IDs differ in score
fields (160 `l2`, 167 `relative`, 77 selected-score IDs; counts overlap):
maximum differences are 10 ULP for L2, 12 for relative residual and 0 for
MSE. ARM64's revised and saved ARM64 summaries match exactly, with zero ULP
distance in all three score fields. For all three replays, same-host native
and live Python decisions have zero mismatches. Candidate proposal order,
admission, winners, assessments and identity dispositions did not change.
The two 116-series archives overlap exactly in IDs and are not combined as
independent observations.

The replay itself used 30.470 process-tree CPU seconds and 29.695 elapsed
seconds (reported within the full `verify.sh` scope above).

## Sanitizers and tests

- Release contracts, capacity, boundary and allocation probes: pass.
- C++ multi-translation-unit link: pass in Release and ASan/UBSan builds.
- Python unittest suite: 24 tests pass.
- ASan/UBSan: contracts, boundaries and capacity pass; leak detection was
  disabled (`ASAN_OPTIONS=detect_leaks=0`).
- TSan: threaded contract passes.
- Dedicated allocation replacement test: Release only, as intended.

## Limitations

`maxEstimatedScratchBytes` gates a documented payload estimate only. It
excludes parser internals, excess vector capacity, allocation headers,
stack frames, exceptions and library/runtime overhead; retained expression
payload is reported separately. The probe observes normal C++ allocation
payload and does not observe every allocator route. No hard byte ceiling or
RSS bound is established.

Work units are deterministic accounting units, not machine instructions,
CPU or wall time. The native MSE pass is precharged as a whole; cancellation
cannot interrupt it mid-pass. Finite training/probe points also do not prove
continuum domain validity. The prototype remains benchmark-local and
supports only its documented small shape/operator/objective envelope.
