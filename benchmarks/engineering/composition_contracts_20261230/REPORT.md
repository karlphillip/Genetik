# Focused composition qualification on x86-64

**Decision.** The two instrumented profiled retries and the revised contract checks passed on x86-64. The outstanding qualification is the [focused run on ARM64](JETSON_TASK.md). The earlier Jetson timeout remains in the historical record.

## Reference check

I verified the 30 files in the [ARM64 evidence manifest](https://github.com/karlphillip/Genetik/tree/df0ee350768b489efc153a8e54ac32176a1e4c34/benchmarks/engineering/intercept_retry_api_bridge_arm64_20261230) and replayed the offline comparison of 36 + 128 saved candidate outputs against the original ARM64 reference. The cross-architecture summary reproduced exactly. The original sanitizer contract exceeded 120 seconds and then completed under a longer allowance. The first successful profiled retry fixture timed out at 120 seconds. That driver stopped before the second ID. Neither record constitutes an observed memory-safety failure or a completed sanitizer test.

## Fixed retry checks

Linux x86-64, GCC 14.2.0, Python 3.12.16 and production headers at `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. The run used the exact source hashes in [x86_64.json](x86_64.json) on the base checkout before committing this directory. The JSON maps the 40 original relative result paths and their checksum manifest to their text contents. Its build record identifies the base HEAD. See [qualify.sh](qualify.sh) for build flags and the [reproduction commands](JETSON_TASK.md). The runner selects the matching host archive.

| Engineering ID | Combined attempts | Profile evaluations | Winning index | Original ASan/UBSan CPU s | Revised ASan/UBSan CPU s | Revised Release CPU s |
|---|---:|---:|---:|---:|---:|---:|
| 141900100 | 948 | 95 | 9 | 6.87 | 7.03 | 0.19 |
| 141900201 | 903 | 47 | 9 | 6.88 | 6.95 | 0.16 |

All six checks matched the archived x86-64 starts, order, scores, work, final expressions and winners. Checksum-bound ARM64 training inputs and the two final profile and selection lines agree with the x86-64 archive. Only x86-64 binaries were executed here. Child CPU comes from the process times of terminated children with clock-tick granularity. These times describe the final focused script run, excluding compilation and preliminary development checks. They do not measure an end-to-end search speedup.

## Contract results

- The original Release checks linked alongside a second translation unit. Release and ASan/UBSan produced identical stdout for each new contract. TSan also matched the independent overlap case. All stderr records were empty. Leak detection was disabled.
- The screen estimate was 1,360,072 bytes on this ABI. One byte less caused preflight refusal. The exact reconstruction allowance of 264,237 units and 5,733 evaluations passed on the ordinary test fixture. Reducing either by one returned a budget refusal after partial work without exposing an earlier winner.
- Cancellation during the second ordinary start preserved the first fit's charges. During two concurrent solves a stop from one thread interrupted the other after its first profiled evaluation. That side charged 854 attempts and returned no winner. The peer finished all 95 profile evaluations and 948 total attempts. The test synchronizes on solver events and uses no sleep.
- Degenerate columns were refused. On a near-dependent pair built to cancel almost exactly, the screen skipped one singular pair and returned no admissible fit. A cubic response scaled by 2^-600 was refused despite squared-error underflow. These are narrow regression examples. The screen still uses a direct determinant and ordinary sums.
- Two Python tests verified that a first-child timeout preserves partial stdout and stderr, the second job still runs, an existing output directory is protected, and incorrect or incomplete results fail.

An earlier ill-conditioning fixture triggered the vanishing-column refusal before reaching pair screening. Separate fixtures now exercise the intended stages. An exploratory GCC TSan build with `-O1 -Werror` stopped on a possible uninitialized optional warning in the existing `ExpressionDerivative.hpp`. The completed TSan and ASan/UBSan runs use `-O0` with warnings as errors. No production source was changed to suppress the diagnostic.

## Limits

The new start and evaluation budgets and screen estimate are documented in [README.md](README.md). There is no process-wide hard byte ceiling or single machine-instruction budget. Cancellation is cooperative. A native ordinary fit that throws on cancellation cannot provide its interrupted LM aggregate, which is marked incomplete. No new scientific panel or assessment access was needed. Neither the old Release comparisons nor the 768-case study was repeated. This work supports a focused ARM64 qualification. It does not qualify a production API, broaden the dictionary or establish new equation-recovery results.
