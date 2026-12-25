# A proposed two-term nonlinear fitting API

This directory contains a C++20 header-only candidate for discussion. It is isolated from the installed headers, CMake targets and default search. The proposed function is for callers who expect a clean, low-dimensional sum of two terms in a finite dictionary. It has no automatic fallback. See [the Jetson review assignment](JETSON_TASK.md) before considering integration.

## Decision and evidence

I replayed both published panels with the original code and the proposal on x86-64 Linux, GCC 14.2.0, using strict optimized floating point. No new searches or fresh confirmation datasets were required. The example and stress tests use synthetic unit fixtures. Only the API sees the 128 training rows. The scorer reconstructs the other splits separately.

| Panel | Calls per implementation | Accepted | Residual refusals | Strict hits | Same-host probe differences |
|---|---:|---:|---:|---:|---:|
| Earlier cascade inputs | 162 | 113 | 49 | 112 | 0 |
| Jetson qualification inputs | 144 | 93 | 51 | 93 | 0 |

All 306 paired probe outputs matched byte for byte on this host, including the work counters, reasons, stage numbers, training metrics and literal expression strings. All reasons and exported expressions matched the corresponding published records. The strict counts use the existing independent score records for those identical expressions. I also re-ran the qualification scorer with the archived 288 raw API and reference records. All fields matched, including all 237 interval counterexamples. The comparison with the unrestricted reference S still has 0 strict wins and 0 strict losses. S had one additional loose hit. These are engineering replay results on existing data. The proposal establishes no speedup, new discovery, or improved generalization.

The strict criterion is MSE at most 1e-24 on training, interpolation and outside-box data with valid axis and corner probes. Loose uses 1e-12. Neither criterion proves functional identity. All 206 accepted API expressions over the two panels had counterexamples. One earlier accepted fit, 71850042, missed the strict outside-box cutoff.

### Host differences

The qualification records from ARM64 GCC 13.3 and the x86-64 runs differed on diagnostic fields for 127 of 144 inputs. In 124 cases only the relative residual changed, by at most 16 binary64 steps. Other differences are listed below. Both local binaries reproduced these differences identically.

* 82160102 had a small difference in MSE and residual. Both hosts declined.
* 82160035 had 951 fitting attempts locally versus 1,037 on Jetson. Both returned the same expression. The residual also varied slightly.
* 82160034 had 1,007 attempts locally versus 880 on Jetson. The best stage changed from 3 to 1 and training MSE from 7.30e-7 to 1.12e-7. Both hosts declined.

No cause is assigned. Do not promise bitwise portability across different math libraries, compilers or machines. The [summary](results/diff.json), [per-case hashes and differences](results/diff.jsonl) and [rescored totals](results/rescore.json) preserve the distinction between local equality and cross-host differences. In each difference record, old and new are the two local probe outputs. The published values are in the pinned qualification archive.

## Proposed contract

~~~cpp
#include "NonlinearPairRegression.hpp"

// problem is a shared_ptr<const RegressionProblem>.
ExpressionGrammar allowed;
allowed.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                     ExpressionKind::Multiply, ExpressionKind::Sin, ExpressionKind::Cos};
ExecutionContext stop;
NonlinearPairFitConfig options;
options.cancellation = &stop;
const auto fit = fitNonlinearPair(problem, allowed, options);
if (fit.succeeded()) {
    std::cout << fit.expression->toString() << '\n';
} else {
    std::cerr << nonlinearPairFitReasonName(fit.reason) << '\n';
}
~~~

* The current input contract is native unweighted MSE, exactly 128 rows, two or three variables, finite input magnitudes at most 2 and target magnitudes at most 1e8. The problem must allow 31 nodes, depth 8, absolute constants of 2 and 30 arithmetic operations. Genetik's ordinary default depth of 6 cannot admit this version. Constant responses and numerically deficient affine designs are declined separately. These restrictions are specific to this candidate.
* The dictionary first tries shifted or scaled unary terms and selected products. Expanded stages try sin, cos or exp on scaled variables, sums, differences or products, with one optional inner unary, first without and then with an intercept. Operators in the grammar are a **final output filter**. The fixed internal dictionary may consider other operators. A disallowed winner causes refusal without a second search. Fitted coefficients need not be members of the grammar's discrete initialization pool. See [the example](example.cpp).
* Relative residual means training L2 error divided by target L2 norm, calculated using iterative hypot. It uses no centering and is distinct from the MSE endpoint. The clean-data default is 1e-12. Zero requires exact equality on training observations. A large offset or underidentified nonlinear model can still mislead this test. Finite predictions on training-derived center, signed-zero and corner probes cannot certify the entire continuous domain.
* Admission reserves 106,358 or 599,352 pair visits for two or three variables and 1,536 fitting loss attempts. Smaller budgets decline before enumeration. The fixed caps are 768 features per stage, 12 starts of up to 128 attempts and 32 expanded projection checks. No process-wide or hard byte cap is claimed. The 16-entry fixed array bounds retained expanded trial records only. Features, expressions, QR, LM and other allocations are separate.
* A borrowed ExecutionContext must outlive the call. A coordinator may call requestStop() concurrently. The solver checks before work, during feature generation, every 256 pair visits, before refinement, through training objective loss admission, and before publication. This is cooperative. A stop can race completion. Completed and partially attempted LM work is retained on cancellation. Operational errors propagate. A refusal never returns an expression.
* Compared with the prototype, the proposal also declines nonzero constant responses explicitly. A restricted grammar, a constant response or cancellation can therefore legitimately change behavior outside the archived inputs.

### Ranking and conditioning

The previous map retained the best expanded proposal per ordered shape pair and sorted all winners before checking at most 16. The replacement stores the best 16 distinct keys in order. When full, its worst retained rank can only improve. An evicted key's old best can never qualify again. A new better trial for the same key can enter normally. Trial rank still uses projection then feature indices.

The tests compare the streaming shortlist to a complete map and sort over 160 streams with 655,360 trials, including collisions, ties and eviction. Direct QR checks cover singular columns, projection disagreement and the coefficient bound. A small-target fixture exercised the previously unobserved refusal path in an actual public call. On this host 16 of 20 expanded QR checks rejected a start. Its MSE was about 3.62e-24 and relative residual about 0.563. The API correctly declined. This is a conditioning regression case and supplies no guarantee about other data.

## Reproduction

Use a separate checkout of the results branch at b0d3d31188cd3b2474c21e732e9c2d4c3295fbca. It includes the earlier solver, archived inputs and qualification records. The earlier solver was published at f352b79f457fabeb5d933458294c1b704e8ab259. Set REFERENCE to the results checkout and OUT to a new absolute scratch directory. From this proposal's repository root run the following in Bash.

~~~bash
set -euo pipefail
d=$PWD/benchmarks/engineering/nonlinear_pair_api_proposal_20261225
r=$REFERENCE/benchmarks/engineering/nonlinear_solver_contract_20261225
test "$(git -C "$REFERENCE" rev-parse HEAD)" = b0d3d31188cd3b2474c21e732e9c2d4c3295fbca
(cd "$r" && sha256sum --strict -c JETSON_SHA256SUMS)
(cd "$d" && sha256sum --strict -c SHA256SUMS)
bash "$d/build.sh" "$PWD" "$r" "$OUT"
python3 -B "$d/compare.py" "$OUT" "$r" "$OUT/replay.jsonl" > "$OUT/replay.json"
cat "$OUT/replay.json"
mkdir "$OUT/rescore"
cp "$r/results/jetson-20261225/fresh/runs.jsonl" "$OUT/rescore/"
python3 -B "$r/qualify.py" score "$OUT" "$OUT/original" "$OUT/rescore"
~~~

The scorer's score subcommand only consumes saved calls and the fixture binary. It does not execute the reference argument. Use the same compiler, platform and floating-point flags for both probes. Compare within-host output first. Expect different per-host diagnostic summaries. The checks are sufficient to continue engineering qualification only.

## Local test coverage

The strict Release example, contracts, multi-translation-unit link, separate ASan/UBSan and TSan contract binaries passed. Leak detection was disabled because of the tracing environment. The asynchronous Release fixture stopped in its first start at 56 attempts on one run. Its timing is scheduler dependent. The instrumented runs observed cancellation before a start. The test allows a fast worker to finish before the stop. Public coverage of cancellation should include a deterministic in-flight test before integration.

The checkout used the GitHub connector, a partial local source tree and hash-checked Genetik headers matching main at 28e9be6b5f930e6ea876e6fa4800df934cc769fb. No installed-package, independent source review, hosted CI, hard allocation guarantee or ARM64 qualification of this new header is claimed.
