# fitNonlinearPair Jetson qualification

This evidence qualifies a narrow, opt-in header-only two-term nonlinear fitter for a separate production proposal. It does not change symbolicRegression(), defaults, or add an automatic evolutionary fallback.

## Revisions

- Reviewed proposal: investigation/nonlinear-pair-api-proposal-20261225 at c163d763f9542674fbd96876e151d603a8a71cde.
- Reference results and original implementation: investigation/nonlinear-solver-contract-results-20261225 at b0d3d31188cd3b2474c21e732e9c2d4c3295fbca.
- Production base: 28e9be6b5f930e6ea876e6fa4800df934cc769fb.
- Production proposal branch is reported separately. It remains unmerged and no PR was opened.

## Finding

The API passed archived differential and saved-score qualification on ARM64. It matched the pinned original API on all 306 calls locally, including return decision, selected literal expression and output record. No additional datasets or evolutionary searches were run.

This supports a separate opt-in API proposal for callers who have already chosen the bounded two-term model family. It does not demonstrate a recovery or computational advantage over the unrestricted reference solver. On the 144-call qualification panel, the API/reference comparison had 0 strict paired wins, 0 strict paired losses and 144 ties; the reference solver had one additional loose hit. All 206 accepted expressions in those panels had interval counterexamples, so none is claimed as a proved generating identity.

### Archived rescore

The 288 saved per-arm records and witness classifications were rescored with the pinned reference scorer. The output is JSON-identical to the saved score archive (SHA-256 122a3127f83b3ebb2ca6433d54df90b94acc4de5bd15a426fb446837ef331073). Both arms had 93 strict numerical hits. API accepted 93 and refused residual on 51; the unrestricted solver accepted 144. On all 93 API-accepted cases, its expression matched the reference expression. API CPU was 52.502731 s versus 50.782027 s for reference (1.033884 ratio); strict-hit/CPU was 1.771 versus 1.831.

### Differential replay

- 162 archived replay calls: zero local proposal-vs-original mismatches in output bytes, decisions or expression strings. Compared with published x86 diagnostics, 144 host-diagnostic records differ as expected; status and expression decisions remain unchanged. See results/diff-records.jsonl for old/new local outputs and results/diff-summary.json for counts.
- 144 qualification calls: zero local mismatches and zero mismatches against published outputs. Calls 82160034, 82160035, and 82160102 retained their independently documented ARM/x86 behaviors; the differences are diagnostic arithmetic/attempts, not an asserted cross-platform bitwise guarantee.

### CPU and memory sample

An alternating-order, 6-input × 3-repeat child-process sample reported original median process CPU 0.5007745 s and proposal 0.4741805 s (candidate faster in 18/18 pairs; median paired delta −0.027351 s). Both had median peak RSS 10,624 KiB (range 10,496–10,624 KiB). This small fixed-input sample is not a hard allocation bound and does not override the full archive's 3.4% greater CPU for the API.

### Cancellation

The public API was stopped during screening and fitting on the same saved synthetic fixture. Partial visits, starts and objective attempts were returned on cancellation. At 80 ms it cancelled after 4,278 pair visits before a fit start; at 120 ms it retained 19,200 visits and 2 fitting attempts; at 200 ms it retained 298,806 visits, 6 starts and 101 fitting attempts. At 300/500 ms, the complete call had already accepted. These timings are scheduler dependent, while the regression test dynamically calibrates cancellation delays and requires observation in both phases in Release. The API uses the existing nested evaluation-cancellation classifier; unexpected operational exceptions propagate.

## Review and limitations

A read-only review of the full header, test additions and documentation found no blocking issue in pair bounds, QR verification after projection, relative-residual admission, cancellation/work accounting, operator filtering or header-only linkage. The reviewer noted a conservative completeness limitation: early stopping uses an absolute MSE threshold (1e-28) while final admission uses relative residual. A tiny-scale target can hit the early stop then fail relative admission; later dictionary stages are not resumed, so the result may abstain even if an unvisited stage could succeed. This cannot produce a false acceptance and is documented in the production API docs.

The contract is deliberately restrictive: native unweighted MSE, exactly 128 rows, 2–3 variables, input magnitude ≤2, target magnitude ≤1e8, expression limits admitting 31 nodes/depth 8/constants ±2/arithmetic operations 30. It uses a fixed feature dictionary, bounded QR/LM work, and the caller grammar only as a final output operator filter. It has no process-wide byte guarantee. Center, signed-zero and input-box-corner probes check finite values but do not prove continuous-domain validity. Numerical agreement is not symbolic equivalence, and execution details can differ across platforms. Constant responses and deficient designs abstain.

## Validation

On Jetson Linux aarch64, GCC 13.3.0, CMake 3.28.3:

- Proposal archive manifests checked; original implementation release build, example, Release contracts and two-TU link passed.
- All 306 archived differential calls and 288 saved scorer calls replayed.
- Production proposal Release contract test, runnable quickstart and standalone header syntax check passed.
- ASan/UBSan and TSan contract binaries passed separately. Leak detection was disabled in ASan due to the tracing environment; timed cancellation tests were skipped under instrumentation and run in Release.
- Installed package built. The broad package script's 300-second consumer build timeout was reproduced; its same partial build was resumed without the wrapper deadline and completed. The installed consumer and new quickstart ran. A relocated installed prefix then built and ran a separate two-TU consumer using only find_package(Genetik).
- Release CTest: fitting, nonlinear-pair, quadratic, symbolic regression, final refinement, symbolic selection, concurrency, selection-strategies quickstart, symbolic quickstart and quadratic quickstart all passed (10/10).

The raw JSONL in results contains only sanitized call outputs, scores and timing rows; no assessment-row data is included. SHA256SUMS records the evidence file hashes.
