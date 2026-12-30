# ARM64 qualification of the optional nonlinear composition fitter

## Decision

The fixed-family composition prototype passed its same-host Release differential qualification on the prescribed 18 disposable and 64 already-used engineering inputs. All 164 policy outputs matched the independently rebuilt ARM64 frozen worker on every field checked by the harness. Cross-architecture comparison preserved training hashes, candidate starts, counters, winner slots, and final expressions; only intermediate floating-point score text differed slightly.

The sanitizer qualification is **incomplete under the supplied timeouts**. The first ASan/UBSan contract run timed out at 120 seconds. With leak detection disabled, that contract binary completed at 262.14 seconds with no ASan/UBSan finding. The separately instrumented profiled-retry worker then timed out at its 120-second per-child limit on its first successful-retry fixture. No second sanitizer worker attempt was made. This is not a sanitizer finding, but it leaves the profiled retry path without completed ASan/UBSan runtime evidence. TSan and installed-consumer qualification were outside the assignment and were not run.

**Recommendation:** the implementation is a reasonable starting point for a separate, narrowly scoped opt-in API proposal, but it is not qualified for direct production integration yet. The proposal should carry forward the exact supported input envelope, resolve the sanitizer runtime timeout for the profiled retry, and specify resource and cancellation semantics explicitly. No production/default/installed API was modified here.

## Provenance and reproduction binding

The handoff is pinned at `0153fdb36ac2c8c96832b27be72aa8443acc64f5`; its parent and frozen production header commit are `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. The comparison reference is `f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93`. `origin/main` at task setup equaled that production base. The prototype was read-only; results were recorded on a separate branch based on that exact main commit.

Environment and frozen commands/limits are in [PREFLIGHT.md](PREFLIGHT.md). The [reproduction guide](REPRODUCE.md), copied [prototype source and scripts](source/), the original x86-64 fixtures, and new per-call ARM64 records are included. The x86-64 inputs/results are retained as a portability reference, not independent observations.

## Independent offline attribution

The `inspect_panel.py` replay checked the retained ARM64 768-case records by their pinned digests. It found:

- 213 attempted S/U rescues; 58 N refusals were short of fitting budget and 30 had no eligible start.
- 54 additional S returns: 45 grid identity proofs, 9 continuous numerical returns later disproved by interval witnesses.
- 96/96 triple-sine targets need a cubic sine argument; the 880 S trials contained 1,617 sine calls and every observed sine argument had syntactic polynomial degree one or two.
- The two U proof wins over S remain cases 140920016 and 140920043.

This used archived training and scoring records only. The 768 scheduled searches and their held-out scores were not rerun.

## Release and same-host parity

The qualification rebuilt the frozen reference worker from the pinned archive and verified the packaged x86-64 manifest first. The extracted candidate binary SHA-256 was `46b202a65c319cc351b3a312c02b13e74e7b5906362761d1e57d53828704dfda`; the ARM64 reference worker hash was `17e5a6f18f25b6b1611392b62b866df2f7270ceda9373229fbbb46d96c194b59`.

| Fixed suite | Inputs | Worker calls | N/S candidate outputs matched | Profile routes | Admitted profile retries | CPU s | Elapsed s | Max candidate RSS KiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Disposable smoke | 18 | 72 | 36/36 | 4 | 0 | 16.159186 | 16.329420 | 14,788 |
| Additional engineering | 64 | 256 | 128/128 | 15 | 2 | 57.313396 | 57.493403 | 14,688 |

The two extra-suite profile admissions were cases 141900100 and 141900201. Each Release call remained within its 3 CPU-second / 10 elapsed-second / 512 MiB limit. Combined measured suite cost was 73.472582 process CPU seconds and 73.822823 elapsed seconds. The extra suite is an x86-reused engineering fixture set, not statistical confirmation.

The multi-translation-unit check compiled the contract translation unit and a second independent translation unit including `Composition.hpp`, then linked and ran them. Release selector, protected-prefix, and profiled-intercept contracts passed. The same-host comparator checked trial ordering, source and pair IDs, ranks, attempt counts, reconstruction counts, selected scores, profile work, winner/admission, and exact expression/refusal text.

## ARM64 versus x86-64

Across all 164 outputs, all training digests matched, all start-kind/source-slot sequences matched, all final winner indices and expressions/refusals matched, and all profile/work counters matched. The output score fields were not bit-identical across architectures:

| Suite | Score values differing / compared | Max absolute difference | Max relative difference | ARM64 vs x86-64 CPU s | ARM64 vs x86-64 max RSS KiB |
|---|---:|---:|---:|---:|---:|
| Smoke | 512 / 620 | 4.440892098500626e-15 | 1.3635917536606471e-15 | 16.159 / 12.510 | 14,788 / 11,888 |
| Extra | 1,799 / 2,178 | 8.881784197001252e-15 | 1.6926460372722197e-15 | 57.313 / 43.831 | 14,688 / 11,876 |

Every changed score was tiny and did not alter candidate selection or counters on these inputs. Timing/RSS comparisons are descriptive across different hosts and toolchains; they do not establish an architecture-independent performance claim.

## Sanitizers

The supplied script's default `timeout 120` expired while running the ASan/UBSan contract executable. A separately recorded run of that same binary with `ASAN_OPTIONS=detect_leaks=0` and a 300-second timeout passed in 262.14 seconds (261.39 user, 0.16 system). Leak detection is therefore not claimed.

The ASan/UBSan worker binary compiled successfully, but the first selected profiled-retry call exceeded the harness's 120-second child timeout. That attempt is preserved in `results/sanitizers/`; the script did not reach its second retry case or final manifest step. No claim is made that the profiled retry passed sanitizer runtime validation. There were no sanitizer diagnostics before either timeout. This ARM64 slowdown is the main qualification gap.

## Source review

The implementation is a self-contained experiment in `genetik_experiment`; it does not change `symbolicRegression()`, GA types, installed headers, defaults, or public target installation. `Expression` results are returned by value and own their node data. The training problem is a shared immutable object; `ExecutionContext` cancellation is borrowed for the synchronous call.

The reviewed numerical flow is internally coherent for its declared envelope: centered affine pair ranking supplies starts; the existing strict evaluator/LM fits ordinary constants; profiled intercept is computed from training residual mean; the Jacobian columns are centered only for an interior profiled bias; and coefficient reconstruction remains the final admission authority. Ranking and exact tie breaks are deterministic. The eight ordinary fits complete first. Both retry routes are gated on refusal, so the extension does not replace an admitted incumbent. The contracts verify these prefix and tie rules.

The limits are intentionally narrow and must remain visible in any API proposal:

- Exactly three variables and 128 unweighted MSE training rows, input magnitudes <=1, finite targets <=1e8, and a fixed grammar/model envelope. This is not a general composition fitter.
- Fixed dictionary sizes and 52,992 screening visits; the options reject too-small allowances before screening. A fixed per-fit cap is 128 loss attempts and total cap is 1,152. Higher option values do not enlarge these constants.
- `CompositionWork` exposes fit and reconstruction/profile counters, but does not state a total machine-operation or hard byte-allocation cap. The 512 MiB limit is only in the external Release harness. The library/vector sizes are bounded by the fixed dictionary, but allocation traffic is not explicitly budgeted.
- Cancellation is polled before preparation, through screening, between fits, around reconstruction, and before publication. A profile fit itself is not passed the borrowed cancellation context; it may finish its bounded call before cancellation is observed.
- Pair screening uses a direct 2x2 determinant and ordinary sums/dots; it rejects a relative small-determinant region but is not a general rank-revealing least-squares method. The final coefficient reconstruction guard prevents the screen from being an admission oracle. The profile mean also uses ordinary summation. More ill-conditioned scales and cancellation-heavy targets need explicit proposal tests.
- Training relative residual <=1e-12 after reconstruction is a numerical admission criterion, not proof of mathematical identity or binary64 equality on unseen points.

The API proposal should decide whether the fixed model family is useful as an explicitly named specialized fitter or whether broader grammar support is required. It should define total work and memory estimates, expose its fixed limits as explicit configuration/result facts, and test active cancellation and concurrent independent calls. Do not silently present it as a general symbolic-regression strategy.

## Scope

No production source/default or previous branch was changed. No archived schedule, fresh scientific dataset, held-out scoring, PR, or merge was performed. The read-only branch/worktree audit completed over 488 refs and 303 worktree records. The workspace hygiene helper returned nonzero because the shared parent contains pre-existing sibling entries outside its allowlist; those paths were preserved and not cleaned. The exact x86 and ARM64 records, summaries, attribution JSON, source hashes and sanitizer timeout records are under `results/` and covered by `SHA256SUMS`.
