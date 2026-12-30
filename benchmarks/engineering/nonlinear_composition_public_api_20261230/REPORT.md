# Explicit nonlinear-composition API: local production qualification

## Decision

The API implementation is locally qualified on ARM64 for its documented,
narrow model family. The 164 retained public-API comparisons match every
normalized non-RSS trace, the Release/ASan/UBSan/TSan checks pass, and the
installed consumer plus relocation sequence passes.

**Do not open a PR yet.** A fresh independent read-only review of this exact
candidate was not available in this execution context. The source was reviewed
read-only again by the implementing agent, but that is not an independent
review. Obtain that review before publication, as requested. No source was
pushed and no hosted workflow was triggered.

## Pins and scope

- Production parent and `origin/main`: `8d8663226691bac7a8eb14a7d633790ad85178b2`.
- Qualified nonlinear-composition source: `6d5c250fef8d1a73b0f2fc90fb2b35ee88ab8641`.
- Prior ARM64 contract evidence: `98566a3b134654c42eca241e60c39ff21651aff0`.
- Prior sanitizer evidence: `5ea74880f7a9ba1b4d3b6bbfa901fd3e97a53f8f`.
- Local candidate branch: `feature/nonlinear-composition-api-20261230`.
- No evolutionary search or new dataset was run. The replay uses the 82
  retained engineering cases and existing reference/candidate archives.

## Public API

`genetik/NonlinearCompositionRegression.hpp` provides
`fitNonlinearComposition(problem, grammar, config)`. The default policy for
this explicitly invoked API is `residualRankedProfiledRetry`; callers can
select the qualified `original` policy. A result owns an expression only on
`accepted`, has stable reason-to-string conversion, and reports training MSE,
relative residual, and fit/reconstruction/screen work.

The implementation is in the installed private detail header
`genetik/detail/NonlinearCompositionRegressionImpl.hpp`. The wrapper does not
alter `symbolicRegression()`, evolution, fitting defaults, checkpoint identity,
or RNG behavior. It has no RNG parameter or random-number calls and never
falls back to evolutionary search. The two fitting APIs remain separately
invoked and composable.

The contract remains fixed to three variables, exactly 128 unweighted-MSE
training rows, finite inputs in `[-1,1]`, bounded finite targets, and the
qualified expression envelope. The caller grammar and problem expression
limits are checked before fitting. Only the qualified dictionary and retry
policies are used; wider user limits do not widen the model family.

## Differential replay

The worker verified each archived input digest, invoked the public API for both
policies, and compared its normalized trace to the retained extracted-worker
record. The original reference workers were not run again. The retained bridge
qualification had already checked extracted-worker rows against parsed
reference-worker output; the raw reference and normalized candidate formats
are intentionally different, so they are not byte-compared directly.

| Measure | Result |
|---|---:|
| Datasets | 82 |
| Policy calls | 164 (`N`: 82, `S`: 82) |
| Matching normalized traces | 164/164 |
| Screening visits per call | 52,992 |
| Starts per call | 8–10 |
| Fit attempts across calls | 75–1,152 |
| Accepted results | N: 55/82; S: 57/82 |
| Replay process-tree CPU | 75.205 s |
| Replay elapsed | 75.757 s |

Every compared row matched: policy, start-kind ordering, source slot, feature
pair, affine rank, start attempt count, relative/L2 score, reconstruction
evaluations, profile counters, total visits, singular pairs, total fit
attempts, winner, and expression. RSS is intentionally excluded from exact
parity. The public wrapper was called in each replay worker and checked against
the private trace for status, winner, expression, and every aggregate public
work field.

Raw per-call outputs and the replay summary are in `results/replay/`.

## Release and package qualification

- New composition contracts and quickstart: passed.
- Archived retry fixtures `141900100` and `141900201`: passed, exact expected
  loss attempts/profile counts (948/95 and 903/47), winner 9.
- Overlapping cancellation: passed; interrupted call charged 854 attempts,
  successful independent peer charged 948 and had 95 profile evaluations.
- Existing focused contracts: nonlinear pair, quadratic polynomial,
  coefficient reconstruction, guarded refinement, constant fitting,
  symbolic regression, final refinement, and concurrency all passed (13/13
  final CTest selection, including the five composition tests).
- Standalone header syntax-only compile: passed.
- Multi-translation-unit build/link: passed in the composition test target and
  installed consumer.
- Portable CI test manifest: passed with 171 registered tests, including the
  new portable and TSan overlap tests. Hosted CI was not triggered.
- Installed-package test: passed through ordinary install, ordinary consumer,
  relocation/removal of producer and first prefix, relocated consumer, package
  metadata/flags, version/component rejection, C++23 consumer, and source
  embedding. A temporary copy of `tests/package_integration.py` changed only
  its build subprocess timeout from 300 to 1,200 seconds; tracked timeout and
  CI files were not changed for this allowance.

The first package attempt identified a missing entry in
`examples/quickstarts/CMakeLists.txt`; the new quickstart was added to the
existing directory list and the entire package sequence was rerun successfully.
That preliminary failed run was not wrapped with process CPU accounting; it
stopped at the missing executable lookup after the ordinary consumer build.
The successful run took 1,597.793 elapsed seconds and 3,147.780 process CPU
seconds (`user=3045.882`, `sys=101.898`). All sanitizer, replay, and final
Release checks are separately recorded below. An exact aggregate CPU total
cannot be reconstructed because of the one unmetered preliminary attempt; its
elapsed and two-job subprocess limits bound it. Based on that bound and the
recorded stages, the 7,200 CPU-second authorization was not exceeded.

## Sanitizers

### GCC ASan/UBSan

GCC 13.3.0, `-O1`, `-fsanitize=address,undefined`,
`-fno-sanitize-recover=all`, frame pointers, strict FP flags, and
`ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` plus
`UBSAN_OPTIONS=halt_on_error=1` were used. No sanitizer finding occurred.

- Contract suite including exact resource boundaries and tiny-scale target:
  pass; about 35 process CPU seconds.
- Fixture 141900100: pass; 948 fitting attempts, 95 profile evaluations.
- Fixture 141900201: pass; 903 fitting attempts, 47 profile evaluations.
- Concurrent cancellation/independent-call case: pass; exact
  `profile_cancelled_after=1 peer_evaluations=95 charged_attempts=854`.
- The original four-check run took approximately 470 process CPU seconds and
  419 elapsed seconds including compile. The updated contract-only rerun after
  adding the final boundary assertions also passed.

### GCC TSan

A strict `-O1` TSan build with `-Werror` first stopped on GCC 13
`-Wmaybe-uninitialized` diagnostics in unchanged `Expression.hpp` and
`ExpressionDerivative.hpp`. The diagnostics were not suppressed: the second
build used only `-Wno-error=maybe-uninitialized`, preserving and printing both
warnings. TSan remained enabled with fail-fast runtime options. The
concurrent-call contract passed with no TSan report and retained the exact
854/948 attempt accounting. This build exception is a toolchain warning issue,
not a source change to Genetik.

## Resource and numerical contracts checked

The contract suite checks 1,360,072 estimated screen bytes, the exact screen
visit requirement, the exact 1,152 maximum fitting allowance and early refusal
one attempt below it, cumulative reconstruction limits at exact and one-unit-
short boundaries, no provisional expression on refusal/cancellation, invalid
policy/grammar, unsupported dimensions/row counts/expression limits,
input-domain rejection, constant response, degenerate design, and the
`1e-100` target scaling case. That tiny-scale case is accepted with finite MSE
and relative residual at or below `1e-12`.

No claim is made that estimated screen payload bytes bound total allocations or
RSS, or that work units guarantee CPU time. Cancellation is cooperative and
its context is borrowed for the synchronous call. Operational exceptions
propagate. A training residual is not a proof of equation identity or
out-of-domain validity.

## Changed files

- `.github/workflows/ci.yml`
- `CMakeLists.txt`
- `README.md`
- `examples/quickstarts/CMakeLists.txt`
- `examples/quickstarts/nonlinear_composition.cpp`
- `genetik/NonlinearCompositionRegression.hpp`
- `genetik/detail/NonlinearCompositionRegressionImpl.hpp`
- `docs/NONLINEAR_COMPOSITION_REGRESSION.md`
- `tests/CMakeLists.txt`
- `tests/CTestCategories.txt`
- `tests/nonlinear_composition_regression.cpp`
- `tests/nonlinear_composition_peer.cpp`
- `tests/fixtures/nonlinear_composition/141900100.tsv`
- `tests/fixtures/nonlinear_composition/141900201.tsv`
- `tests/installed/CMakeLists.txt`
- `tests/installed/main.cpp`
- `tests/installed/nonlinear_composition.cpp`
- `tests/installed/nonlinear_composition_peer.cpp`
- `tests/package_integration.py`
- `scripts/check_ci_manifest.py`
- This report, replay code, fixture generator/controls, retained reference
  archives, reproduction notes, and sanitized replay outputs under this
  directory.

## Repository hygiene check

`python3 scripts/check_hygiene.py --workspace` was attempted. It found Python
bytecode created by the run, which was removed from this worktree, and numerous
pre-existing sibling worktrees/directories that the repository-wide workspace
check classifies as unexpected. Those prior worktrees were preserved as
requested. The source diff itself passes `git diff --check`.

## Compatibility and recommendation

The change is additive and explicitly opt-in. The public API takes immutable
training data and a caller grammar, returns an owned result or typed refusal,
and does not change ordinary search behavior. The installed package exposes
the implementation dependency through its normal header-only install; strict
floating-point requirements remain inherited from `Genetik::Genetik`.

**Recommendation:** the implementation is locally ready for the requested
fresh independent read-only review. Do not open the production PR until that
review has accepted the complete final diff. A proposed PR title is:

> Add opt-in nonlinear composition fitting API

Suggested description: describe the fixed three-variable/128-row domain, both
policies and residual-ranked default, typed refusals/work accounting, no
`symbolicRegression()` integration, and the Release, 164-output replay,
ASan/UBSan, TSan, multi-TU, and installed relocation results. Include the
memory-estimate/CPU-time caveats above.
