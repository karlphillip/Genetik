# Nonlinear composition fit, benchmark-only C++ extraction

[ARM64 qualification assignment](JETSON_TASK.md) · [Original ARM64 results](https://github.com/karlphillip/Genetik/tree/f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93/benchmarks/engineering/intercept_retry_confirmation_arm64_20261230)

The 768-case study was the prospective confirmation of the earlier 256-case screen. The next question is whether an opt-in caller can reproduce the fitted models, work and refusal behavior without relying on the instrumented executable. This directory introduces a standalone prototype for that purpose. The production library, install list, evolutionary search, default settings and all earlier experiments are unchanged.

## Independent readback

The pre-run commit was `9b8ee4624d981068b357c58e135fc4c49491c6ab` and the results commit was `f5863c65cd53ed6c8dc0aaf98b550b7b493e4e93`. I checked the results manifest and replayed the fixed audit, analysis and decision on saved records. The verification JSON, per-case CSV and decision matched byte for byte. Only the analysis CPU and elapsed fields differed in the summary. No training on those inputs was repeated.

| Outcome over 768 | Original N | Ranked S | Uniform U |
|---|---:|---:|---:|
| Returned | 467 | 521 | 484 |
| Strict numerical hits | 464 | 518 | 481 |
| Restricted identity proofs | 336 | 381 | 351 |
| Worker CPU seconds | 171.35 | 176.47 | 176.61 |

S preserved every accepted N result. Its 45–0 proof comparison against N and 32–2 against U passed the two frozen Holm tests. The stratified bootstrap intervals for net proof gains were [34, 56] and [20, 41]. The S/N worker CPU ratio was 1.02988. These comparisons used the experimental N fitter. This investigation does not measure a gain over the released `fitNonlinearPair()` or `symbolicRegression()`.

### Which refusals changed?

Of 301 N refusals, 58 had insufficient allowance and 30 had no eligible start. Of the 213 retries, 54 returned a fit and 159 still refused. Every new return was a strict numerical hit. The nine new continuous-coefficient fits all have interval counterexamples.

| Family | Additional grid proofs | Additional continuous strict hits |
|---|---:|---:|
| Biased product | 25 | 3 |
| Sine with offset | 13 | 6 |
| Nonlinear product | 7 | 0 |
| Other five families | 0 | 0 |

Uniform selection had two unique proof wins over S, on 140920016 and 140920043. Both are grid sine-offset cases. The U worker chose slot 3 where S chose slot 2 (zero-based). The prototype retains the prespecified ranking and does not tune it to those failures.

### Why triple sine is separate

All 96 triple-sine targets contain `sin(b*x0*x1*x2)` up to variable order. The screen builds arguments from single variables, squares, pairwise products, and sums of at most two of those atoms. Multiplication outside the sine cannot supply a missing argument inside it. The 880 recorded S trials contained 1,617 sine calls in their reconstructed expressions. Every sine argument had syntactic polynomial degree at most two. The restricted checker treats a call as an atom keyed by its argument. The target's cubic sine atom is absent from the model class. This explains the lack of restricted proofs. It makes no claim about impossibility of approximation or all analytic transformations.

`inspect_panel.py` reproduces these counts from the two hash-checked archived logs, without generating observations or executing a fit.

## C++20 prototype

```cpp
#include "Composition.hpp"
#include <iostream>

// Given the caller’s 128 training rows inside a function
auto training = RegressionProblem::create(rows, {31, 8, 2.0});
using namespace genetik_experiment;
auto result = fitNonlinearComposition(training, CompositionPolicy::ranked);
if (result.succeeded()) {
    const auto& score = result.work.trials.at(*result.winner).score;
    std::cout << result.expression->toString() << " relative residual " << score.relative << '\n';
}
```

Include the directory containing Genetik's headers and this directory. The prototype is outside the installed API. Its screen, projected tangent ranking, bounded LM profile and coefficient reconstruction sequence derive from the frozen source in the results commit above. The implementation uses native C++ objects end to end. It has no worker subprocess, file, target formula, assessment data or RNG dependency.

- Explicitly select `original` for N or `ranked` for S. The uniform arm is a research control. The caller selects the fixed dictionary by calling this function. There is no custom grammar argument.
- Exactly 128 unweighted native MSE rows, three inputs with absolute values at most one, finite targets up to 1e8 in magnitude, and problem limits allowing 31 nodes, depth eight, constants up to two and 30 operations. The returned model uses the fixed expression envelope. The prototype conservatively refuses constant responses and designs with a dictionary column centered squared norm at most 1e-22. These input guards extend the reference worker's checks and can decline additional inputs outside the tested fixtures. They do not certify identifiability.
- N screens 52,992 combinations and fits two single and six paired starts. After refusal, the first exhausted paired slot among indices 2 through 6 can supply a ninth, bias-free start. S finishes N before considering an additional fit. Only a refusal with 128 attempts left qualifies. S chooses the lowest finite, nonnegative post-reconstruction relative residual among exhausted first-eight starts, breaking equal scores by original slot. It profiles the root intercept using the original clipped seed. The two retry types are distinct.
- Fixed per-fit allowance 128, total 1,152. Lower configured ceilings cause a preflight refusal. Higher values never raise these bounds. Limits on LM attempts exclude screening and coefficient reconstruction. Separate counters expose reconstruction charges, profiled work, attempts and source slots. They do not represent total machine operations or a bound on total allocated bytes. The external worker cap of 512 MiB applies only to the Release qualification harness.
- Explicit refusal statuses carry no provisional expression. Unexpected operational and allocation exceptions propagate. Cancellation polls before preparation, during screening, between fitting and reconstruction, and before publication. One fit can finish before a stop takes effect. The borrowed execution context must outlive the call. The fixed reconstruction gate admits relative residual at most 1e-12 on training. This neither certifies exact identity nor guarantees future behavior on unseen inputs.

## x86-64 engineering tests

The frozen worker and the extracted header were built with GCC 14.2, C++20, `-O3 -DNDEBUG -fno-fast-math -ffp-contract=off -pthread`, against production headers at `7f9e845780d1c9442822dccf1d1a2b0dedd38aab`. The two differential suites use only engineering fixtures and do not read held-out data.

| Suite | Inputs | Matched policy outputs | Profiled retries | Admitted after retry |
|---|---:|---:|---:|---:|
| Disposable | 18 | 36 / 36 | 4 | 0 |
| Additional engineering inputs | 64 | 128 / 128 | 15 | 2 |

The additional suite exercised successful retries on 141900100 and 141900201. Both also matched under ASan/UBSan instrumentation. The comparison checks start kind and source, feature IDs, affine ranks, attempts, selected relative and L2 training scores, reconstruction evaluation counts, profiled work counters, screen counts, final winner index and literal expression or refusal. Intermediate expression strings and every allocator event are outside this comparison.

See [raw records and summaries](x86_64/) and their [checksums](x86_64/SHA256SUMS). These are the first differential runs. The runner uses a three-second CPU, ten-second elapsed and 512 MiB address-space limit per Release child, with 180 CPU and 300 elapsed seconds per suite. Parent-observed child RSS can include inherited pages. These tests establish same-host compatibility on the stated inputs. There is no speed comparison against the streaming reference worker. The two builds do different diagnostic I/O.

The Release contracts include preflight refusals, routing boundaries, tie handling, cancellation before work, preservation, owned output and accounting. Multi-translation-unit linking and ASan/UBSan contracts passed. Leak detection was disabled locally. Active cancellation latency, TSan, deployment, full installed-package use and production review remain outside this qualification. The verifier rejected an intentionally altered trial in disposable test scratch.

I separately ran the packaged qualification script on the same x86-64 engineering inputs. Its 328 worker output comparisons against the first run matched after omitting timing and RSS. Its two differential suites used 13.999 and 44.422 process-tree CPU seconds. These are repeatability checks on the same inputs. Compilation and sanitizers are outside those totals. An initial setup attempt stopped before compilation because a sparse checkout lacked an unrelated evidence tree. The final script extracts the pinned build script and frozen source subtree directly. It completed successfully end to end.
