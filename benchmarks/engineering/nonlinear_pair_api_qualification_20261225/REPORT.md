# Qualification report

## Decision

The API is qualified for a separate, opt-in production proposal. It is not a general symbolic-regression replacement and does not demonstrate a discovery or throughput advantage over unrestricted search. The production branch remains unmerged; no PR is opened by this investigation.

## Exact replay

The proposal at c163d763f9542674fbd96876e151d603a8a71cde was run against the original implementation/reference results at b0d3d31188cd3b2474c21e732e9c2d4c3295fbca. Both supplied manifests passed.

On Jetson Linux aarch64 (GCC 13.3.0, CMake 3.28.3), the final production-header replay made 306 paired calls: 162 archived and 144 qualification. Within-host byte differences: 0. Decision differences: 0. Expression differences: 0. No calls were missing. The 144 qualification outputs also matched published results. The 144 published x86 diagnostic differences in the historical panel are host-math/attempt differences described in README; they are not edited or hidden.

The 288 saved arm scores were recomputed using the pinned reference scorer. JSON equality with the archived score rows is exact. SHA-256: 122a3127f83b3ebb2ca6433d54df90b94acc4de5bd15a426fb446837ef331073.

| Arm | Accepted | Strict numerical hits | Loose hits | Invalid | Process CPU | Strict hits / CPU s |
|---|---:|---:|---:|---:|---:|---:|
| API | 93 | 93 | 93 | 0 | 52.502731 s | 1.771 |
| Unrestricted solver | 144 | 93 | 94 | 0 | 50.782027 s | 1.831 |

On the 144-call qualification comparison, paired strict outcomes were 0 wins / 0 losses / 144 ties. On all 93 accepted API calls, the literal expression matched the unrestricted solver. The API used 3.39% more CPU overall. These are replayed existing records, not independent scientific confirmation. All 206 accepted API expressions in the two original panels had interval counterexamples. Numerical threshold success is not a symbolic-identity proof.

## Resource and interruption probes

The six-input, three-repeat alternating child-process sample had original median CPU 0.5007745 s and API median CPU 0.4741805 s (18/18 API-faster pairs; median paired delta −0.027351 s). Both median peak RSS values were 10,624 KiB; observed range 10,496–10,624 KiB. This small host sample cannot establish a portable memory ceiling. The full-call replay's CPU total is more representative for interpreting the solver cost and showed the API's 3.4% overhead.

Cancellation was requested at five delays on the saved public fixture. At 80 ms the call retained 4,278 screening visits. At 120 ms it retained 19,200 visits and 2 fitting loss attempts. At 200 ms it retained 298,806 visits, 6 starts and 101 fitting attempts. At 300/500 ms it had already completed with acceptance. Release regression coverage dynamically calibrates and observes cancellation during both screening and fitting; it also checks pre-cancelled work is zero. Timing points are scheduler-dependent diagnostics, not contractual thresholds.

The API admits only two or three variables, exactly 128 unweighted-MSE rows, input magnitude ≤2, target magnitude ≤1e8, expression limits of 31 nodes/depth 8/constants ±2/arithmetic operations 30. It can visit at most 106,358 or 599,352 pairs, use up to 12 starts ×128 fitting loss attempts, 32 QR checks and 768 features per stage. It has no hard byte-allocation cap. The output grammar is a final operator filter, not a way to narrow internal feature search. Refusal is intentional for constant response, deficient affine design, invalid domain, unsupported resource settings or excluded winning operators. Center/signed-zero/corner probes do not prove continuous-domain safety.

## Review

An independent read-only review of the complete production diff/header/test/doc additions found no blocking issue in pair bounds, QR verification after projection, relative-residual admission, cancellation/work accounting, output operator filtering, or header-only linkage.

One conservative completeness limitation remains: a candidate at absolute training MSE ≤1e-28 stops later dictionary stages, while final admission uses relative residual. A tiny-scale target can hit the stop threshold and then fail relative admission; later stages are not resumed. That creates an abstention possibility, never a false acceptance. It is documented in docs/NONLINEAR_PAIR_REGRESSION.md and should be addressed before broadening the API's claims or target-scale range.

Other caveats: fixed low-dimensional dictionary; conditioning/scale sensitivity; finite probe checks only; mathematical identity unresolved/disproved for the archived accepted numerical fits; diagnostic floating-point fields vary across hosts. No general recovery claim, cross-platform bitwise guarantee, hard memory ceiling or automatic evolutionary fallback is made.

## Build and regression validation

- Original proposal Release build, example, test contract and two-translation-unit check passed.
- Production Release nonlinear pair tests and runnable quickstart passed.
- Existing focused Release regression CTest passed: fitting, nonlinear pair, quadratic polynomial, symbolic regression, final refinement, symbolic selection, concurrency, selection-strategies quickstart, symbolic quickstart and quadratic quickstart (10/10).
- Standalone header syntax compile passed.
- ASan/UBSan and TSan contract binaries passed separately. Leak detection was disabled because of the tracing environment. Timed asynchronous cancellation tests were skipped under instrumentation and run in Release.
- Package producer installed successfully. The broad consumer build exceeded the integration script's fixed 300-second subprocess timeout once. The existing partial build was resumed, not recreated, and all consumer targets completed. Installed consumer and nonlinear-pair quickstart passed. A copied/relocated installed prefix independently built and ran a separate multi-TU consumer with find_package(Genetik); all source/header references resolved through the package.
- Final production diff passed git diff --check. No production default or symbolicRegression implementation changed.

## Evidence files

- results/diff-records.jsonl: 306 per-call local comparison records.
- results/diff-summary.json: aggregate local/published comparisons.
- results/rescored-calls.jsonl: 288 scorer output records.
- results/resource-runs.jsonl: fixed-subset repeated CPU/RSS records.
- results/cancellation-phases.tsv: cancellation-stage measurements.
- SHA256SUMS: file hashes.
